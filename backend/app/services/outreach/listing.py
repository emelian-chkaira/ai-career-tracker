"""The company list: which one address to write to, how the e-mail is filled in, and the state of every row."""

import re

from sqlalchemy.orm import Session

from app.crawler import places
from app.models import User
from app.repositories import outreach as repo
from app.services.fit_service import get_cv

from . import finder

PLACEHOLDERS = {"company", "greeting", "role_line", "my_name"}


# ------------------------------------------------------------------ defaults from the user's preferences
def preferred_filters(profile: dict) -> dict:
    """The search filters that follow from what the user said they look for (Settings, Job preferences)."""
    profile = profile or {}
    countries = profile.get("countries") or ([profile["country"]] if profile.get("country") else [])
    sectors = profile.get("sectors") or []
    job_types = set(profile.get("job_types") or [])
    return {
        "countries": places.expand(countries, profile.get("regions")),
        "city": ", ".join(profile.get("cities") or [])[:200],
        "domain": "",
        "keyword": "",
        "source": "all",
        "sectors": [] if sectors == ["tech"] else sectors,
        "sponsors_only": bool(profile.get("sponsor_needed")),
        "tech_only": sectors == ["tech"],
        "internships_only": bool(job_types) and job_types <= set(repo.STUDENT),
        "skip_contacted": True,
    }


def default_template(profile: dict) -> dict:
    """A neutral starting text. The [brackets] must be filled in before anything can be sent."""
    profile = profile or {}
    job_types = set(profile.get("job_types") or [])
    internship = not job_types or bool(job_types & set(repo.STUDENT))
    skills = ", ".join((profile.get("skills") or [])[:5])
    wanted = "an internship" if internship else "a position"
    about = "[One or two sentences: who you are, what you study or do, and something you built.]"
    if skills:
        about += f" I mainly work with {skills}."
    return {
        "subject": ("Internship" if internship else "Application") + " request at {company}",
        "body": f"""{{greeting}}

I am looking for {wanted} [start month and length] and would like to do it at {{company}}.{{role_line}}

{about}

My CV is attached. Would you be open to a short call, or could you point me to the person who handles this?

Kind regards,
{{my_name}}""",
    }


# ------------------------------------------------------------------ one address
# words in a shared inbox's name that say which country's office it is
COUNTRY_WORDS = {
    "NL": "nl netherlands nederland benelux",
    "BE": "be belgium belgie belgique benelux recrutement",
    "DE": "de germany deutschland dach bewerbung ausbildung karriere",
    "AT": "at austria osterreich dach bewerbung karriere",
    "CH": "ch switzerland schweiz suisse dach bewerbung karriere recrutement",
    "IT": "italy italia lavoraconnoi risorseumane selezione",
    "FR": "fr france recrutement candidature candidatures",
    "ES": "es spain espana",
    "GB": "uk gb london",
    "US": "us usa",
    "LU": "lu luxembourg recrutement",
    "AE": "ae uae dubai",
    "SA": "ksa saudi",
    "QA": "qa qatar",
    "PL": "pl poland",
    "IN": "india",
    "SE": "sweden",
    "DK": "dk denmark",
    "NO": "norway",
    "other region": "mea apac latam americas asia africa",
}


def other_office(entry: dict, country: str) -> bool:
    """office.austria@ or info-at@ while looking for the Netherlands, or an agency's inbox on another country's domain.
    The name test is never applied to people (jan.de.vries)."""
    if not country:
        return False
    local, domain = entry["email"].lower().split("@", 1)
    ending = domain.rsplit(".", 1)[-1]
    ending = "GB" if ending == "uk" else ending.upper()
    if not entry.get("own_domain") and ending in COUNTRY_WORDS and ending != country:
        return True
    if entry["kind"] == "person":
        return False
    tokens = set(re.split(r"[._+-]", local))
    named = {c for c, words in COUNTRY_WORDS.items() if tokens & set(words.split())}
    return bool(named) and country not in named


def pick(emails: list[dict], country: str = "") -> str | None:
    """The one address to write to: a hiring inbox, else a named person, else the general inbox. Doubtful ones never."""
    for kind in ("hiring", "person", "general"):
        for e in emails:  # already sorted by the finder: own domain and best source first
            if e["source"] in ("hunter", "web search") and e["kind"] == "person":
                continue  # an employee outside HR: choose by hand if you want them
            doubtful = e.get("check") or finder.PRIVACY.search(e["email"].split("@")[0]) or other_office(e, country)
            if e["kind"] == kind and not doubtful and (e.get("own_domain") or e["source"] != "website"):
                return e["email"]
    return None


# ------------------------------------------------------------------ the e-mail
def short_name(company: str) -> str:
    return re.sub(
        r"[,\s]+(B\.?V\.?|N\.?V\.?|GmbH|AG|S\.?p\.?A\.?|S\.?r\.?l\.?|Ltd\.?|Inc\.?|LLC|SE)$", "", company, flags=re.I
    )


def greeting(company: str, entry: dict | None) -> str:
    """A first name only when a source that knows the person gave it; never guessed from the address."""
    name = ((entry or {}).get("name") or "").strip()
    if name and (entry["source"] == "added by you" or (entry["kind"] == "person" and entry["source"] != "website")):
        words = [w for w in re.split(r"\s+", name) if w]
        if entry["source"] == "added by you" or (len(words) >= 2 and all(w[0].isalpha() for w in words)):
            return f"Dear {words[0]},"
    if entry and entry["kind"] == "person":  # one person, name unknown: "team" would read as a mass mail
        return "Hello,"
    return f"Dear {short_name(company)} team,"


def render(tpl: dict, company: str, entry: dict | None, intern_title: str | None, my_name: str) -> dict:
    values = {
        "company": short_name(company),
        "greeting": greeting(company, entry),
        "role_line": f" I saw your opening “{intern_title}” and would be glad to be considered for it or a related one."
        if intern_title
        else "",
        "my_name": my_name,
    }

    def fill(text: str) -> str:
        return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), text)

    return {"subject": fill(tpl["subject"])[:150], "body": fill(tpl["body"])}


def problems(tpl: dict) -> list[str]:
    text = tpl["subject"] + "\n" + tpl["body"]
    out = [f"Fill in {b}" for b in re.findall(r"\[[^\]\n]{2,120}\]", text)]
    out += [f"Unknown placeholder {{{p}}}" for p in sorted(set(re.findall(r"\{(\w+)\}", text)) - PLACEHOLDERS)]
    return out


def my_name(db: Session, user: User) -> str:
    cv = get_cv(db, user)
    return ((cv or {}).get("name") if isinstance(cv, dict) else None) or user.name or "[Your name]"


# ------------------------------------------------------------------ rows
def tech_evidence(vacancies: int, description: str | None, site_terms: list[str]) -> str:
    """Why this company counts as tech, or "" when nothing says so."""
    if vacancies:
        return f"{vacancies} tech vacanc{'y' if vacancies == 1 else 'ies'} seen"
    own = finder.tech_terms(description or "")
    if own:
        return "describes itself: " + ", ".join(own[:3])
    if len(site_terms) >= 2:  # one word can come from a cookie notice
        return "website: " + ", ".join(site_terms[:3])
    return ""


def batch(d: dict) -> dict:
    return {"ids": [], "chosen": {}, "off": [], "on": [], "country": {}, "any_field": [], **d.get("batch", {})}


def dead_addresses(d: dict) -> set[str]:
    return {e for e, v in d.get("checked", {}).items() if v.get("status") in finder.DEAD}


def intern_titles(db: Session, countries: dict[int, str]) -> dict[int, str]:
    """An open internship to name in the e-mail: only one whose first place is in the country searched for."""
    out: dict[int, str] = {}
    for cid, title, country in repo.student_titles(db, list(countries)):
        if countries[cid] in ("", country):
            out.setdefault(cid, title.strip())
    return out


def rows(db: Session, d: dict) -> list[dict]:
    b = batch(d)
    if not b["ids"]:
        return []
    companies = repo.companies_by_id(db, b["ids"])
    searched_in = {cid: b["country"].get(str(cid), "") for cid in b["ids"]}
    titles = intern_titles(db, searched_in)
    vacancies = repo.tech_vacancy_counts(db, b["ids"])
    state: dict[int, str] = {}
    for m in d["messages"]:
        cid = int(m["company_id"])
        if m.get("replied"):
            state[cid] = "replied"
        elif m["status"] == "sent" and state.get(cid) != "replied":
            state[cid] = "sent"
        else:
            state.setdefault(cid, "draft")
    used: dict[str, str] = {}
    dead = dead_addresses(d)
    out = []
    for cid in b["ids"]:
        c = companies.get(cid)
        if not c:
            continue
        rec = d["contacts"].get(str(cid))
        emails = (rec or {}).get("emails", [])
        chosen = b["chosen"].get(str(cid))
        alive = [e for e in emails if e["email"] not in dead]
        to = chosen if chosen in {e["email"] for e in alive} else pick(alive, searched_in[cid])
        status = state.get(cid)
        if not status:
            status = "not searched" if rec is None else "no address" if not to else "ready"
        note = ""
        domain = finder.base_domain(c.website) or finder.base_domain(c.careers_url)
        if domain and finder.SKIP_DOMAIN.search(domain):  # an applicant-tracking system, not the company
            domain = None
        tech = tech_evidence(vacancies.get(cid, 0), c.description, (rec or {}).get("tech_terms", []))
        if not tech and (rec or {}).get("advert"):
            tech = f"advert: {rec['advert']}"
        if status == "ready" and not tech and cid not in b["any_field"]:
            status, note = "not confirmed tech", "Nothing says this is a tech company. Tick it if you know it is."
        if to and status == "ready":
            if to in used:
                status, note = "duplicate", f"Same address as {used[to]}"
            used.setdefault(to, c.name)
        out.append(
            {
                "company_id": cid,
                "company": c.name,
                "city": c.city,
                "country": c.country,
                "searched_in": searched_in[cid] or c.country,
                "website": c.website,
                "to": to,
                "verdict": d.get("checked", {}).get(to or "", {}).get("status"),
                "emails": [{**e, "dead": e["email"] in dead} for e in emails],
                "intern_title": titles.get(cid),
                "tech": tech,
                "vacancies": vacancies.get(cid, 0),
                "domain": domain,
                "hunted": bool((rec or {}).get("hunter_at")),
                "web": bool((rec or {}).get("web_at")),
                "status": status,
                "note": note,
                "included": (status == "ready" and cid not in b["off"])
                or (status == "not confirmed tech" and cid in b["on"]),
            }
        )
    return out


def _missing(d: dict, listed: list[dict]) -> list[dict]:
    """Wanted companies without an address, those with an open internship first."""
    any_field = set(batch(d)["any_field"])
    todo = [r for r in listed if r["status"] == "no address" and (r["tech"] or r["company_id"] in any_field)]
    return sorted(todo, key=lambda r: (not r["intern_title"], -r["vacancies"]))


def hunter_queue(d: dict, listed: list[dict]) -> list[dict]:
    return [r for r in _missing(d, listed) if not r["hunted"] and r["domain"]]


def web_queue(d: dict, listed: list[dict]) -> list[dict]:
    return [r for r in _missing(d, listed) if not r["web"]]


def check_queue(listed: list[dict]) -> list[dict]:
    """Companies still to be written to whose picked address was not checked yet, the ticked ones first: checks can cost
    money and run out."""
    todo = [r for r in listed if r["status"] in ("ready", "not confirmed tech") and r["to"] and not r["verdict"]]
    return sorted(todo, key=lambda r: not r["included"])
