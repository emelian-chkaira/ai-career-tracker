"""Many companies at once: filter them (starting from the user's job preferences), find one address each, and send one
personal copy of the same request. One e-mail per company, ever."""

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.crawler import boards, places, student_terms
from app.models import User
from app.repositories import outreach as repo
from app.repositories import saved_searches as search_repo
from app.schemas.outreach import (
    AdvertRunIn,
    CampaignRunIn,
    HunterRunIn,
    ListRowIn,
    OutreachFilters,
    SearchRunIn,
    TemplateIn,
    WebRunIn,
)
from app.services.outreach import finder, listing, runs, sending, store, tasks
from app.usecases.outreach import address_out

SERVICES = {"hunter": ("Hunter.io", finder.hunter_left), "tavily": ("Tavily", finder.tavily_left)}
SERVICES["reoon"] = ("Reoon", finder.reoon_left)


def _following(db: Session, user: User) -> list[int]:
    return [int(s.params["follow_company"]) for s in search_repo.follows(db, user.id)]


def options(db: Session, user: User) -> dict:
    counts = [(code, n) for code, n in repo.company_counts(db) if code]
    return {
        "countries": [
            {"code": code, "name": places.COUNTRIES.get(code, (code,))[0], "companies": n} for code, n in counts
        ],
        "domains": repo.domains(db),
        "sources": {
            "following": len(_following(db, user)),
            "pipeline": len(repo.pipeline_company_ids(db, user.id)),
        },
        "preferred": listing.preferred_filters(user.profile),
    }


def _match(db: Session, user: User, d: dict, f: OutreachFilters, limit: int) -> tuple[int, int, list[dict]]:
    only = None
    if f.source == "following":
        only = _following(db, user)
    elif f.source == "pipeline":
        only = repo.pipeline_company_ids(db, user.id)
    skip = set(listing.batch(d)["ids"])
    if f.skip_contacted:
        skip |= {int(m["company_id"]) for m in d["messages"]}
    return repo.match(db, f, only, skip, limit)


def match(f: OutreachFilters, db: Session, user: User) -> dict:
    d = store.load(user.id)
    total, known, rows = _match(db, user, d, f, 8)
    return {
        "total": total,
        "unsearched": len(_unsearched(d)),
        "known_tech": known,
        "sample": [{k: r[k] for k in ("id", "name", "city", "interns")} for r in rows],
    }


def _unsearched(d: dict) -> list[int]:
    """Companies on the list that an interrupted search (stopped, or the server restarted) never reached."""
    return [i for i in listing.batch(d)["ids"] if str(i) not in d["contacts"]]


def search(body: SearchRunIn, db: Session, user: User) -> dict:
    """Adds the next `limit` companies matching the filters to the list and looks up their addresses."""
    d = store.load(user.id)
    room = runs.MAX_LIST - len(listing.batch(d)["ids"])
    left_over = _unsearched(d)  # finished first
    if room <= 0 and not left_over:
        raise AppError(400, f"The list is full ({runs.MAX_LIST}). Clear it first.")
    _, _, rows = _match(db, user, d, body, max(min(body.limit, room), 0))
    if not rows and not left_over:
        raise AppError(404, "No new company matches these filters.")
    if tasks.running(user.id):
        raise AppError(409, tasks.BUSY)
    ids = [r["id"] for r in rows]
    # the country each company was found for decides which of its inboxes and openings fit
    elsewhere = [r["id"] for r in rows if body.countries and r["country"] not in body.countries]
    where = repo.job_countries(db, elsewhere, body.countries) if elsewhere else {}
    fallback = body.countries[0] if len(body.countries) == 1 else ""
    with store.edit(user.id) as d:
        b = listing.batch(d)
        b["ids"] += ids
        for r in rows:
            home = r["country"] if not body.countries or r["country"] in body.countries else None
            b["country"][str(r["id"])] = home or where.get(r["id"]) or fallback
        if not body.tech_only:
            b["any_field"] += ids
        d["batch"] = b
        d["filters"] = body.model_dump(exclude={"limit"})
    return tasks.start(user.id, "search", len(left_over) + len(ids), runs.search, user.id, left_over + ids)


def task_state(user: User) -> dict:
    return {"task": tasks.current(user.id)}


def task_stop(user: User) -> dict:
    tasks.stop(user.id)
    return {"ok": True}


# ------------------------------------------------------------------ lookup services
def account(service: str, user: User) -> dict:
    key = store.key(user.id, service)
    return {"key": bool(key), "left": SERVICES[service][1](key) if key else None}


def _queued(service: str, queue, db: Session, user: User, nothing: str) -> tuple[str, list[dict]]:
    key = store.key(user.id, service)
    if not key:
        raise AppError(400, f"Add your {SERVICES[service][0]} key in Settings, Integrations first.")
    d = store.load(user.id)
    todo = queue(d, listing.rows(db, d))
    if not todo:
        raise AppError(400, nothing)
    return key, todo


def hunter_run(body: HunterRunIn, db: Session, user: User) -> dict:
    nothing = "No company without an address is left to ask Hunter about."
    key, todo = _queued("hunter", listing.hunter_queue, db, user, nothing)
    todo = todo[: body.limit]
    return tasks.start(user.id, "hunter", len(todo), runs.hunt, user.id, todo, key)


def web_run(body: WebRunIn, db: Session, user: User) -> dict:
    nothing = "No company without an address is left to search for."
    key, todo = _queued("tavily", listing.web_queue, db, user, nothing)
    todo = todo[: body.limit]
    return tasks.start(user.id, "web", len(todo), runs.web_search, user.id, todo, key)


def check_run(db: Session, user: User) -> dict:
    nothing = "Every picked address is already checked."
    key, todo = _queued("reoon", lambda _, listed: listing.check_queue(listed), db, user, nothing)
    return tasks.start(user.id, "check", len(todo), runs.check, user.id, todo, key)


def advert_options(country: str, user: User) -> dict:
    profile = user.profile or {}
    words = [*student_terms.board_terms(country), *(profile.get("titles") or [])]
    unique = list({w.strip().lower(): w.strip() for w in words if w.strip()}.values())
    if not settings.outreach_adverts:
        why = "Off on this server: set CAREERS_OUTREACH_ADVERTS=true to allow it."
    elif not boards.available():
        why = "JobSpy is not installed (pip install -r requirements-boards.txt)."
    else:
        why = boards.applies(runs.BOARD, country)
    return {"words": unique[:6], "unavailable": why}


def advert_run(body: AdvertRunIn, user: User) -> dict:
    why = advert_options(body.country, user)["unavailable"]
    if why:
        raise AppError(400, why)
    words = [w.strip()[:60] for w in body.words if w.strip()]
    if not words:
        raise AppError(400, "Type at least one search word.")
    wanted = (user.profile or {}).get("sectors") or []
    return tasks.start(
        user.id,
        "boards",
        len(words),
        runs.board_search,
        user.id,
        words,
        body.country,
        body.city.strip(),
        body.per_word,
        wanted,
    )


# ------------------------------------------------------------------ the list
def _template(d: dict, user: User) -> dict:
    return d.get("template") or listing.default_template(user.profile)


def _row_out(r: dict) -> dict:
    keys = ("company_id", "company", "city", "country", "website", "to", "verdict", "intern_title", "tech")
    return {k: r[k] for k in (*keys, "status", "note", "included")} | {"emails": [address_out(e) for e in r["emails"]]}


def get_list(db: Session, user: User) -> dict:
    d = store.load(user.id)
    tpl = _template(d, user)
    listed = listing.rows(db, d)
    return {
        "rows": [_row_out(r) for r in listed],
        "template": tpl,
        "problems": listing.problems(tpl),
        "filters": d.get("filters"),
        "hunter_waiting": len(listing.hunter_queue(d, listed)),
        "web_waiting": len(listing.web_queue(d, listed)),
        "check_waiting": len(listing.check_queue(listed)),
    }


def put_row(cid: int, body: ListRowIn, user: User) -> dict:
    with store.edit(user.id) as d:
        b = listing.batch(d)
        if body.to is not None:
            b["chosen"][str(cid)] = body.to
        if body.included is not None:
            b["off"] = [x for x in b["off"] if x != cid] + ([] if body.included else [cid])
            b["on"] = [x for x in b["on"] if x != cid] + ([cid] if body.included else [])
        d["batch"] = b
    return {"ok": True}


def clear_list(only_empty: bool, db: Session, user: User) -> dict:
    """Empties the list, or only drops companies with nothing to write to. Sent e-mails and found addresses are kept."""
    if tasks.running(user.id):
        raise AppError(409, "Wait for the running task, or stop it first.")
    with store.edit(user.id) as d:
        b = listing.batch(d)
        keep = [r["company_id"] for r in listing.rows(db, d) if r["to"]] if only_empty else []
        d["batch"] = {**b, "ids": keep} if keep else {}
    return {"ok": True}


def put_template(body: TemplateIn, user: User) -> dict:
    with store.edit(user.id) as d:
        d["template"] = body.model_dump()
    return {"problems": listing.problems(body.model_dump())}


def _entry(row: dict) -> dict | None:
    return next((e for e in row["emails"] if e["email"] == row["to"]), None)


def preview(cid: int, db: Session, user: User) -> dict:
    d = store.load(user.id)
    row = next((r for r in listing.rows(db, d) if r["company_id"] == cid), None)
    if not row:
        raise AppError(404, "That company is not in the list.")
    out = listing.render(
        _template(d, user), row["company"], _entry(row), row["intern_title"], listing.my_name(db, user)
    )
    signature = d["settings"]["signature"]
    return {**out, "to": row["to"], "body": out["body"] + ("\n\n" + signature if signature else "")}


def run(body: CampaignRunIn, db: Session, user: User) -> dict:
    d = store.load(user.id)
    tpl = _template(d, user)
    bad = listing.problems(tpl)
    if bad:
        raise AppError(400, "The e-mail is not ready. " + "; ".join(bad[:3]))
    sending.gmail_account(db, user)
    if body.attach_cv and not repo.cv_info(db, user.id):
        raise AppError(400, "Upload your CV PDF first, or untick 'Attach CV'.")
    wanted, name, todo = set(body.company_ids), listing.my_name(db, user), []
    for r in listing.rows(db, d):
        if r["company_id"] not in wanted or not r["included"]:
            continue
        entry = _entry(r)
        mail = listing.render(tpl, r["company"], entry, r["intern_title"], name)
        mail |= {"company_id": r["company_id"], "to": r["to"], "to_name": ((entry or {}).get("name") or "")[:120]}
        todo.append({"company_id": r["company_id"], "company": r["company"], "mail": mail})
    if not todo:
        raise AppError(400, "Nothing to send: tick companies that have an address and were not written to yet.")
    return tasks.start(user.id, body.mode, len(todo), runs.deliver, user.id, todo, body.mode, body.attach_cv)
