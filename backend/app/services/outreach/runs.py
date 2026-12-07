"""The background work: look up addresses (websites, web search, Hunter, adverts), check them, send."""

import datetime as dt
import logging
import random
from concurrent.futures import ThreadPoolExecutor

from app.core.db import SessionLocal
from app.crawler import boards, sectors
from app.models import Company, User
from app.schemas.outreach import SendIn
from app.services import ingest_service as ing

from . import finder, sending, store
from .listing import batch, dead_addresses, pick, short_name

log = logging.getLogger("outreach")
FRESH = dt.timedelta(days=14)  # an address search younger than this is not repeated
SEND_SPACING = (30, 75)  # seconds between two sent e-mails, so it does not look like a blast
MAX_LIST = 500
BOARD = "indeed"  # of the job boards JobSpy reads, the one that rarely blocks
KEPT = ("hunter", "web search", "added by you")  # addresses a new website search must not drop


# ------------------------------------------------------------------ addresses
def save_contacts(user_id, company_id: int, found: dict, hunted: bool = False) -> dict:
    """Store a fresh search, keeping what other services or the user added before."""
    with store.edit(user_id) as d:
        old = d["contacts"].get(str(company_id)) or {}
        new = {e["email"] for e in found["emails"]}
        found["emails"] += [e for e in old.get("emails", []) if e["email"] not in new and e.get("source") in KEPT]
        hunted_at = store.now() if hunted else old.get("hunter_at")
        record = {"found_at": store.now(), **found, **({"hunter_at": hunted_at} if hunted_at else {})}
        d["contacts"][str(company_id)] = record
    return record


def _search_one(task: dict, user_id, company_id: int) -> None:
    if task["_stop"].is_set():
        return
    data = store.load(user_id)
    rec = data["contacts"].get(str(company_id))
    found_at = store.parse((rec or {}).get("found_at"))
    if not (found_at and "tech_terms" in rec and dt.datetime.now(dt.UTC) - found_at < FRESH):
        try:
            with SessionLocal() as db:
                company = db.get(Company, company_id)
                if company:
                    task["current"] = company.name
                    country = batch(data)["country"].get(str(company_id), "")
                    found = finder.find(db, user_id, company, web_key=store.key(user_id, "tavily"), country=country)
                    save_contacts(user_id, company_id, found)
        except Exception as e:  # one broken website must not end the run
            log.warning("address search failed for company %s: %s", company_id, e)
            task["errors"].append(f"company {company_id}: {str(e)[:100]}")
    task["done"] += 1


def search(task: dict, user_id, ids: list[int]) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:  # four different websites at a time
        list(pool.map(lambda cid: _search_one(task, user_id, cid), ids))
    task["note"] = "Search stopped." if task["_stop"].is_set() else f"Searched {task['done']} companies."


def _lookup(task: dict, user_id, todo: list[dict], ask, mark: str, pause: float) -> tuple[int, str | None]:
    """Ask a service about one company at a time. -> (companies that now have an address, why it stopped early)."""
    hits, failed_in_a_row = 0, 0
    for item in todo:
        if task["_stop"].is_set():
            break
        task["current"] = item["company"]
        found, error = ask(item)
        if error:  # a used-up allowance or a bad key fails every time: stop instead of hammering
            task["errors"].append(f"{item['company']}: {error}"[:200])
            failed_in_a_row += 1
            if failed_in_a_row >= 2:
                return hits, error
        else:
            failed_in_a_row = 0
            with store.edit(user_id) as d:
                rec = d["contacts"][str(item["company_id"])]
                have = {e["email"] for e in rec["emails"]}
                rec["emails"] += [e for e in found if e["email"] not in have]
                rec[mark] = store.now()
                hits += bool(pick(rec["emails"], item["searched_in"]))
        task["done"] += 1
        task["_stop"].wait(pause)
    return hits, None


def hunt(task: dict, user_id, todo: list[dict], key: str) -> None:
    def ask(item):
        found, error = finder.from_hunter(key, item["domain"])
        return finder.hunter_entries(found, item["domain"]), error

    hits, stopped = _lookup(task, user_id, todo, ask, "hunter_at", 0.3)
    task["note"] = (
        f"Stopped. {stopped}. {hits} addresses added."[:200]
        if stopped
        else f"Hunter checked {task['done']} companies: {hits} now have an address picked."
    )


def web_search(task: dict, user_id, todo: list[dict], key: str) -> None:
    def ask(item):
        found, error = finder.from_web(key, short_name(item["company"]), item["domain"], item["searched_in"])
        entries = [{**e, "kind": finder.kind(e["email"])} for e in found]
        return sorted(entries, key=lambda e: (bool(e["check"]), finder.RANK[e["kind"]])), error

    hits, stopped = _lookup(task, user_id, todo, ask, "web_at", 0.7)  # the free key allows about 100 a minute
    task["note"] = (
        f"Stopped. {stopped}. {hits} addresses added."[:200]
        if stopped
        else f"Searched the web for {task['done']} companies: {hits} now have an address picked."
    )


# ------------------------------------------------------------------ are the addresses alive? (Reoon)
def check(task: dict, user_id, todo: list[dict], key: str) -> None:
    stop, tally = task["_stop"], {"fine": 0, "unsure": 0, "dead": 0}
    failures: list[str] = []

    def one(item: dict) -> None:
        if stop.is_set():
            return
        email = item["to"]
        for _ in range(3):  # a dead address: try the company's next best one
            task["current"] = email
            verdict, error = finder.verify(key, email)
            if error:
                failures.append(error)
                task["errors"].append(f"{item['company']}: {error}"[:200])
                if len(failures) >= 3:
                    stop.set()  # a bad key or no credits left fails every time
                break
            with store.edit(user_id) as d:
                d.setdefault("checked", {})[email] = {"status": verdict, "at": store.now()}
                dead = dead_addresses(d)
                emails = (d["contacts"].get(str(item["company_id"])) or {}).get("emails", [])
            unsure = verdict in ("catch_all", "unknown")
            tally["dead" if verdict in finder.DEAD else "unsure" if unsure else "fine"] += 1
            if verdict not in finder.DEAD:
                break
            email = pick([e for e in emails if e["email"] not in dead], item["searched_in"])
            if not email or stop.is_set():
                break
        task["done"] += 1

    with ThreadPoolExecutor(max_workers=4) as pool:  # Reoon asks for at most 5 at once
        list(pool.map(one, todo))
    task["note"] = (
        f"Stopped. {failures[-1]}"[:200]
        if len(failures) >= 3
        else f"Checked: {tally['fine']} fine, {tally['unsure']} the server would not confirm, "
        f"{tally['dead']} dead (removed)."
    )


# ------------------------------------------------------------------ job adverts (JobSpy): addresses employers print
def from_adverts(found: list[tuple[str, dict]], wanted: list[str]) -> dict[str, dict]:
    """Employers whose adverts in the wanted sectors print an address: {employer: {"jobs": [...], "emails": [...]}}."""
    out: dict[str, dict] = {}
    for employer, job in found:
        if wanted and sectors.classify(job["title"]) not in wanted:
            continue
        emails = finder.extract(job["description"])
        if not emails:
            continue
        own = finder.base_domain(job.get("company_site"))
        got = out.setdefault(employer, {"jobs": [], "emails": {}})
        got["jobs"].append(job)
        for email in emails:
            got["emails"].setdefault(
                email,
                {
                    "email": email,
                    "kind": finder.kind(email),
                    "source": "job posting",
                    "name": "",
                    "note": job["title"][:160],
                    "where": job.get("board_url") or job["url"],
                    "own_domain": finder.matches(email, own),
                    "check": "",
                },
            )
    for got in out.values():
        got["emails"] = sorted(
            got["emails"].values(), key=lambda e: (finder.RANK[e["kind"]], not e["own_domain"], e["email"])
        )
    return out


def _keep_employer(user_id, country: str, employer: str, got: dict) -> bool:
    """Save one employer as the tracker's board search does, and list it. False when already listed or written to."""
    with SessionLocal() as db:
        existed = ing.find_company(db, employer)
        company = ing.add_company(db, employer, website=got["jobs"][0].get("company_site"), source=f"board:{BOARD}")
        if not existed:
            company.country = country
        db.commit()
        cid = company.id
        try:
            ing.store_jobs(db, company, got["jobs"], source=f"board:{BOARD}", expire=False)
            db.commit()
        except Exception as e:  # the address is what matters here
            db.rollback()
            log.warning("could not store adverts of %s: %s", employer, e)
    with store.edit(user_id) as d:
        rec = d["contacts"].setdefault(
            str(cid), {"found_at": store.now(), "domain": None, "emails": [], "notes": [], "links": []}
        )
        have = {e["email"] for e in rec["emails"]}
        rec["emails"] += [e for e in got["emails"] if e["email"] not in have]
        rec["advert"] = got["jobs"][0]["title"][:160]
        b = batch(d)
        new = cid not in b["ids"] and not any(int(m["company_id"]) == cid for m in d["messages"])
        if new and len(b["ids"]) < MAX_LIST:
            b["ids"].append(cid)
            b["country"][str(cid)] = country
            d["batch"] = b
            return True
    return False


def board_search(task: dict, user_id, words: list[str], country: str, city: str, per_word: int, wanted: list) -> None:
    added, read, with_address = 0, 0, set()
    for word in words:
        if task["_stop"].is_set():
            break
        task["current"] = f"“{word}” on Indeed"
        found, error = boards.search_site(BOARD, word, country, location=city, results=per_word, hours_old=24 * 30)
        read += len(found)
        for employer, got in from_adverts(found, wanted).items():
            if pick(got["emails"], country):
                with_address.add(employer)
                added += _keep_employer(user_id, country, employer, got)
        task["done"] += 1
        if error:  # a block: asking again right away would only make it worse
            task["errors"].append(error[:200])
            task["note"] = f"Indeed stopped answering. Try again later. {added} companies added."
            return
    task["note"] = f"Read {read} adverts: {len(with_address)} employers print an address, {added} new in your list."


# ------------------------------------------------------------------ sending
def deliver(task: dict, user_id, todo: list[dict], mode: str, attach_cv: bool) -> None:
    made, failed_in_a_row = 0, 0
    stop = task["_stop"]
    for i, item in enumerate(todo):
        if stop.is_set():
            break
        d = store.load(user_id)
        cap = d["settings"]["daily_cap"]
        if mode == "send" and store.sent_today(d) >= cap:
            task["note"] = f"Daily limit of {cap} reached after {made}. Press Send again tomorrow for the rest."
            return
        if any(int(m["company_id"]) == item["company_id"] for m in d["messages"]):
            task["done"] += 1  # written to in the meantime: never twice
            continue
        task["current"] = item["company"]
        try:
            with SessionLocal() as db:
                sending.send(db, db.get(User, user_id), SendIn(**item["mail"], mode=mode, attach_cv=attach_cv))
            made, failed_in_a_row = made + 1, 0
        except Exception as e:
            log.warning("outreach %s failed for company %s: %s", mode, item["company_id"], e)
            task["errors"].append(f"{item['company']}: {getattr(e, 'detail', None) or e}"[:200])
            failed_in_a_row += 1
            if failed_in_a_row >= 3:
                task["note"] = f"Stopped after 3 failures in a row. {made} done."
                return
        task["done"] += 1
        if i < len(todo) - 1:
            stop.wait(random.uniform(*SEND_SPACING) if mode == "send" else 0.5)
    word = "sent" if mode == "send" else "saved as Gmail drafts"
    task["note"] = f"{made} e-mail(s) {word}." + (" Stopped by you." if stop.is_set() else "")
