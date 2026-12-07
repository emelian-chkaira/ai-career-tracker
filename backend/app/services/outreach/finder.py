"""Where a company's hiring e-mail addresses can honestly be found, best first:

  1. its own job postings already in the database ("send your CV to stage@...");
  2. people from that company who e-mailed you (your Gmail, via the Inbox's extracted e-mails);
  3. the addresses the company publishes on its own website (contact, careers, about, imprint pages); when the plain
     download shows none, a few of those pages again in a headless browser, for sites built with JavaScript;
  4. optionally Hunter.io (your own API key; its free plan has a small monthly allowance).

Nothing is guessed: no "firstname.lastname@" patterns and no probing of mail servers."""

import datetime as dt
import html
import re
import time
import urllib.robotparser
from urllib.parse import unquote, urljoin, urlparse

import httpx
from sqlalchemy.orm import Session

from app.core import netguard
from app.core.config import settings
from app.core.errors import AppError
from app.crawler import discovery, places
from app.models import Company
from app.repositories import outreach as repo

EMAIL = re.compile(
    r"(?<![\w.+-])([A-Za-z0-9][A-Za-z0-9._%+-]{0,63}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}\.)+[A-Za-z]{2,24})(?![\w-])"
)
# name [at] company [dot] com, name(at)company.nl, name AT company DOT com
OBFUSCATED = re.compile(  # bracketed: name[at]company.nl, name (at) company [dot] nl
    r"([A-Za-z0-9._%+-]{1,64})\s*(?:\[at\]|\(at\)|\{at\}|\[@\]|\(@\))\s*([A-Za-z0-9-]{1,63}(?:(?:\s*(?:\[dot\]|\(dot\))\s*|\.)[A-Za-z0-9-]{1,63}){1,4})",
    re.I,
)
SPELLED = re.compile(  # spelled out, only with "dot" too, so prose like "code at scale. We" is not an address
    r"\b([A-Za-z0-9._%+-]{1,64}) +(?:at|AT) +([A-Za-z0-9-]{1,63}(?: +(?:dot|DOT) +[A-Za-z0-9-]{1,63}){1,3})\b"
)
DOT = re.compile(r"\s*(?:\[dot\]|\(dot\)|\s+dot\s+)\s*", re.I)

HIRING = re.compile(
    r"^(hr|werk|studentenbureau|stagebureau|jobs?|careers?|career|e-?recruit\w*|recruit\w*|talent\w*|werving\w*|werkenbij|werken\w*|vacature\w*|sollicit\w*|stages?|stagiair\w*|"
    r"internships?|interns?|people|peopleandculture|people-?culture|hiring|apply|applications?|bewerbung\w*|karriere|personal|"
    r"rh|recrutement|emploi|candidatures?|lavoraconnoi|risorseumane|selezione|hrm|empleo|rrhh|trabajo|work|join|joinus|jobsnl|"
    r"graduates?|campus|university|students?|early-?careers?)([._-].*)?$",
    re.I,
)
HIRING_END = re.compile(
    r"[._-](stagebureau|recruitment|jobs|careers|internships?|sollicitaties?)$", re.I
)  # region-stagebureau@
GENERAL = re.compile(
    r"^(info|contact|hello|hallo|hi|office|mail|welcome|kontakt|contatti|contacto|team|general|reception|algemeen)([._-].*)?$",
    re.I,
)
SKIP_LOCAL = re.compile(
    r"^(no-?reply|do-?not-?reply|donotreply|mailer-daemon|postmaster|webmaster|abuse|privacy|gdpr|dpo|dataprotection|datenschutz|"
    r"security|invoices?|billing|factu\w*|accounts?-?payable|crediteuren|debiteuren|press|pers|media|newsletter|unsubscribe|"
    r"support|helpdesk|service|klantenservice|orders?|sales|marketing|legal|compliance|whistleblow\w*|ethics|investors?|ir)([._-].*)?$",
    re.I,
)
PRIVACY = re.compile(r"privacy|gdpr|datenschutz|dataprotection|data-protection|\bdpo\b", re.I)  # anywhere in the name
SKIP_DOMAIN = re.compile(
    r"(example\.|acme\.|sentry|wixpress|domain\.com$|email\.com$|yourdomain|company\.com$|test\.com$|greenhouse\.io|lever\.co|workday|"
    r"smartrecruiters|recruitee|teamtailor|homerun|personio|successfactors|taleo|icims|jobvite|ashbyhq|workable|bamboohr|"
    r"linkedin\.com|indeed\.|glassdoor|cloudflare|googlemail\.com$|sendgrid|mailchimp|hubspot|salesforce\.com$)",
    re.I,
)
# form placeholders (your@mail.com) and the ids error trackers use as addresses
NOT_A_MAILBOX = re.compile(
    r"^(your|you|yourname|your[._-]?e?-?mail|e-?mail|name|username|john\.doe|jane\.doe|[0-9a-f]{16,})$", re.I
)
ASSET = re.compile(r"\.(png|jpe?g|gif|svg|webp|css|js|ico|woff2?)$", re.I)

# Pages that usually publish addresses, in the languages the tracker covers
PATHS = [
    "/contact",
    "/contact-us",
    "/contactus",
    "/kontakt",
    "/contatti",
    "/contacto",
    "/nous-contacter",
    "/careers",
    "/jobs",
    "/werken-bij",
    "/vacatures",
    "/stage",
    "/stages",
    "/karriere",
    "/carriere",
    "/lavora-con-noi",
    "/empleo",
    "/about",
    "/about-us",
    "/over-ons",
    "/impressum",
    "/imprint",
    "/colofon",
    "/mentions-legales",
]
LINK_HINT = re.compile(
    r"contact|kontakt|contatt|career|karriere|carri[eè]re|jobs?\b|werken|vacature|stage|intern|join|about|over-ons|impressum|imprint|colofon|mentions",
    re.I,
)
SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu"}
MAX_PAGES = 14
BROWSER_PAGES = 4  # pages opened in a real browser when the plain download shows no usable address


def base_domain(host_or_url: str | None) -> str | None:
    if not host_or_url:
        return None
    host = urlparse(host_or_url if "//" in host_or_url else "//" + host_or_url).hostname or ""
    parts = [p for p in host.lower().split(".") if p]
    if len(parts) < 2:
        return None
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def matches(email: str, domain: str | None) -> bool:
    d = email.rsplit("@", 1)[-1].lower()
    return bool(domain) and (d == domain or d.endswith("." + domain))


def kind(email: str) -> str:
    local = email.split("@", 1)[0]
    if HIRING.match(local) or HIRING_END.search(local):
        return "hiring"
    if GENERAL.match(local):
        return "general"
    if re.fullmatch(r"[a-z]+([._-][a-z]+){1,2}\d{0,2}", local, re.I):  # first.last, f.last, first_last
        return "person"
    return "other"


def clean(email: str) -> str | None:
    e = unquote(email).strip().strip(".,;:()[]<>\"'").lower()
    e = e.split("?", 1)[0]
    if not EMAIL.fullmatch(e) or ASSET.search(e):
        return None
    local, dom = e.rsplit("@", 1)
    if (
        NOT_A_MAILBOX.match(local)
        or SKIP_LOCAL.match(local)
        or PRIVACY.search(local)
        or SKIP_DOMAIN.search(dom)
        or len(local) > 40
    ):
        return None
    return e


def _cfemail(hexstr: str) -> str:
    """Cloudflare's 'email protection' encoding (data-cfemail / /cdn-cgi/l/email-protection#...)."""
    try:
        b = bytes.fromhex(hexstr)
        return "".join(chr(c ^ b[0]) for c in b[1:])
    except ValueError:
        return ""


def extract(text: str) -> list[str]:
    """Every address in a page or posting: plain, mailto:, HTML entities, Cloudflare-protected and [at]/[dot] spellings."""
    t = html.unescape(re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text or ""))  # JSON in pages
    out = [m.group(1) for m in EMAIL.finditer(t)]
    out += [unquote(m) for m in re.findall(r"mailto:([^\"'?>\s]+)", t, re.I)]
    out += [_cfemail(h) for h in re.findall(r"(?:data-cfemail=\"|email-protection#)([0-9a-fA-F]{6,})", t)]
    plain = re.sub(r"<[^>]+>", " ", t)
    for m in [*OBFUSCATED.finditer(plain), *SPELLED.finditer(plain)]:
        out.append(f"{m.group(1)}@{DOT.sub('.', m.group(2)).replace(' ', '')}")
    seen, res = set(), []
    for e in out:
        c = clean(e)
        if c and c not in seen:
            seen.add(c)
            res.append(c)
    return res


class _Site:
    def __init__(self):
        self.c = httpx.Client(
            headers={"User-Agent": settings.user_agent, "Accept-Language": "en,nl;q=0.8,de;q=0.6"},
            follow_redirects=True,
            timeout=10,
            # every request, redirects included: a company website must not point the server at a private address
            event_hooks={"request": [lambda r: netguard.check_host(r.url.host)]},
        )
        self.robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def allowed(self, url: str) -> bool:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.netloc:  # mailto:, tel: and the like are not pages
            return False
        root = f"{u.scheme}://{u.netloc}"
        if root not in self.robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.c.get(root + "/robots.txt")
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except (httpx.HTTPError, AppError):
                rp = None
            self.robots[root] = rp
        rp = self.robots[root]
        return rp is None or rp.can_fetch(settings.user_agent, url)

    def get(self, url: str) -> tuple[str, str] | None:
        if not self.allowed(url):
            return None
        try:
            r = self.c.get(url)
        except (httpx.HTTPError, AppError):
            return None
        if r.status_code != 200 or "html" not in r.headers.get("content-type", "html"):
            return None
        return str(r.url), r.text[:1_500_000]


# words that say a company works with technology, in the languages the tracker covers
TECH_WORDS = {
    "software": r"software",
    "SaaS": r"saas",
    "cloud": r"cloud (?:platform|computing|solutions?|services?|infrastructure|native)",
    "data": r"data (?:platform|science|analytics|engineering|solutions?)|big data|business intelligence",
    "AI": r"artificial intelligence|machine learning|kunstmatige intelligentie|intelligenza artificiale|AI[- ](?:powered|platform|driven|solutions?|agents?)",
    "cybersecurity": r"cyber ?security|information security",
    "developers": r"developers?|devops|APIs?\b",
    "IT services": r"IT[- ](?:services?|solutions?|consultancy|consulting|infrastructure|dienstverlen\w+)|ICT",
    "digital": r"digital (?:platform|products?|agency|transformation|solutions?)|app development|web development",
    "engineering tech": r"semiconductors?|embedded systems?|robotics|fintech|medtech|deep ?tech",
}


def tech_terms(page: str) -> list[str]:
    """Which technology words the visible text of a page uses (scripts and styles are not text)."""
    text = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", page or "")
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return [
        name
        for name, pattern in TECH_WORDS.items()
        if re.search(rf"\b(?:{pattern})", text, 0 if name in ("IT services", "AI") else re.I)
    ]


def _hinted_links(page: str, base: str) -> list[str]:
    """The page's links to contact, careers and about pages, contact pages first."""
    links = re.findall(r"<a\s[^>]*href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", page, re.I | re.S)
    hinted = [
        urljoin(base, h) for h, txt in links if LINK_HINT.search(h) or LINK_HINT.search(re.sub(r"<[^>]+>", "", txt))
    ]
    pages = [u for u in dict.fromkeys(hinted) if urlparse(u).scheme in ("http", "https")]
    return sorted(pages, key=lambda u: not re.search(r"contact|kontakt|contatt", u, re.I))


def _start_url(company: Company, domain: str) -> str | None:
    start = company.website or (f"https://{domain}" if domain else None)
    return start if not start or "//" in start else "https://" + start


def _public(url: str) -> bool:
    u = urlparse(url)
    if u.scheme not in ("http", "https"):
        return False
    try:
        netguard.check_host(u.hostname or "")
    except AppError:
        return False
    return True


def from_browser(company: Company, domain: str) -> tuple[list[dict], list[str], list[str]]:
    """The same site opened in a headless browser, for pages that show their text only after JavaScript ran.
    A few pages only: the home page, then the contact and careers pages it links to. Same return as from_website."""
    start = _start_url(company, domain)
    if not start:
        return [], [], []
    site, found, read, terms = _Site(), {}, [], []
    root = f"{urlparse(start).scheme}://{urlparse(start).netloc}"
    queue, done = [start], set()
    try:
        while queue and len(done) < BROWSER_PAGES:
            url = queue.pop(0).split("#")[0].rstrip("/") or root
            if url in done or base_domain(url) != domain or not site.allowed(url):
                continue
            done.add(url)
            got = discovery.render_html(url, settings.user_agent, _public)
            if got and base_domain(got[0]) == domain:
                final, body = got
                read.append(final)
                for e in extract(body):
                    found.setdefault(e, final)
                if any(kind(e) == "hiring" and matches(e, domain) for e in found):
                    break
                if len(done) == 1:
                    terms = tech_terms(body)
                    queue = _hinted_links(body, final)
            if len(done) == 1 and not queue:  # no links to follow: try the usual address
                queue = [root + "/contact"]
    finally:
        site.c.close()
    return [{"email": e, "source": "website", "where": page} for e, page in found.items()], read, terms


def from_website(company: Company, domain: str) -> tuple[list[dict], list[str], list[str]]:
    """Addresses published on the company's own site. Returns (found, pages read, tech words on the home page)."""
    start = _start_url(company, domain)
    if not start:
        return [], [], []
    site, found, read, queue = _Site(), {}, [], [start]
    if company.careers_url and base_domain(company.careers_url) == domain:
        queue.append(company.careers_url)
    root = f"{urlparse(start).scheme}://{urlparse(start).netloc}"
    queue += [root + p for p in PATHS]
    done: set[str] = set()
    terms: list[str] = []
    while queue and len(read) < MAX_PAGES:
        url = queue.pop(0).split("#")[0].rstrip("/") or root
        if url in done or base_domain(url) != domain:
            continue
        done.add(url)
        got = site.get(url)
        time.sleep(0.25)  # polite: one page at a time
        if not got:
            continue
        final, body = got
        read.append(final)
        for e in extract(body):
            found.setdefault(e, final)
        if len(read) == 1:  # the home page: follow its own links to contact / careers / about pages first
            terms = tech_terms(body)
            queue = _hinted_links(body, final)[:10] + queue
    site.c.close()
    return [{"email": e, "source": "website", "where": page} for e, page in found.items()], read, terms


def from_postings(db: Session, company_id: int) -> list[dict]:
    rows = repo.postings_with_addresses(db, company_id)
    out: dict[str, dict] = {}
    for title, url, desc in rows:
        for e in extract(desc or ""):
            out.setdefault(e, {"email": e, "source": "job posting", "where": url, "note": title})
    return list(out.values())


def from_inbox(db: Session, user_id, company_id: int, domain: str | None) -> list[dict]:
    rows = repo.senders(db, user_id, company_id, domain)
    out: dict[str, dict] = {}
    for sender, subject, when in rows:
        m = re.search(r"<([^>]+)>", sender or "")
        name = (sender or "").split("<")[0].strip().strip('"') if m else ""
        e = clean(m.group(1) if m else (sender or ""))
        if e:
            out.setdefault(
                e,
                {
                    "email": e,
                    "source": "your inbox",
                    "name": name,
                    "note": f"wrote to you: {subject or ''}"[:160],
                    "where": str(when or ""),
                },
            )
    return list(out.values())


def from_hunter(api_key: str, domain: str) -> tuple[list[dict], str | None]:
    """Hunter.io domain search (one request = one credit). Returns (found, error)."""
    try:
        r = httpx.get(
            "https://api.hunter.io/v2/domain-search",
            params={"domain": domain, "limit": 10, "api_key": api_key},
            timeout=20,
        )
    except httpx.HTTPError as e:
        return [], f"cannot reach Hunter ({str(e)[:60]})"
    if r.status_code != 200:
        try:
            msg = r.json()["errors"][0]["details"]
        except Exception:
            msg = f"HTTP {r.status_code}"
        return [], f"Hunter: {msg}"
    out = []
    for x in r.json().get("data", {}).get("emails", []):
        e = clean(x.get("value") or "")
        if not e:
            continue
        name = " ".join(filter(None, [x.get("first_name"), x.get("last_name")]))
        out.append(
            {
                "email": e,
                "source": "hunter",
                "name": name,
                "note": " · ".join(
                    filter(
                        None,
                        [
                            x.get("position"),
                            x.get("department"),
                            f"{x.get('confidence')}% confidence" if x.get("confidence") else None,
                        ],
                    )
                ),
                "where": (x.get("sources") or [{}])[0].get("uri", ""),
                "department": x.get("department") or "",
            }
        )
    return out, None


RANK = {"hiring": 0, "person": 1, "general": 2, "other": 3}
SOURCE_RANK = {"job posting": 0, "your inbox": 1, "website": 2, "web search": 3, "hunter": 4}


def _label(domain: str | None) -> str:
    return (domain or "").split(".")[0]


def web_matches(email: str, domain: str | None, name: str) -> str | None:
    """Is a searched-up address really this company's? "own": its domain (any ending). "check": a longer domain that starts
    with it (daftrucks.com for daf.com). None: somebody else's (a university, an agency, a directory)."""
    theirs = _label(base_domain(email.rsplit("@", 1)[-1]))
    mine = _label(domain) or re.sub(r"[^a-z0-9]", "", name.lower())
    if not mine or not theirs:
        return None
    if theirs == mine:
        return "own"
    return "check" if len(mine) >= 3 and theirs.startswith(mine) else None


def from_web(api_key: str, name: str, domain: str | None, country: str = "") -> tuple[list[dict], str | None]:
    """One Tavily web search (1 credit) for the company's hiring address, and the addresses printed on the result pages.
    Only addresses on the company's own domain are kept. Returns (found, error)."""
    if domain and SKIP_DOMAIN.search(domain):  # an applicant-tracking system, not the company: go by its name
        domain = None
    where = places.COUNTRIES.get(country, ("",))[0]
    query = " ".join(filter(None, [name, domain, where, "internship recruitment HR contact email"]))
    try:
        r = httpx.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"query": query[:380], "max_results": 10, "search_depth": "basic", "include_raw_content": "text"},
            timeout=45,
        )
    except httpx.HTTPError as e:
        return [], f"cannot reach Tavily ({str(e)[:60]})"
    if r.status_code != 200:
        why = {
            401: "the API key is not accepted",
            429: "too many requests, wait a minute",
            432: "this month's free searches are used up",
        }
        return [], f"Tavily: {why.get(r.status_code, f'HTTP {r.status_code}')}"
    out: dict[str, dict] = {}
    for hit in r.json().get("results") or []:
        for email in extract(" ".join(filter(None, [hit.get("content"), hit.get("raw_content")]))[:400_000]):
            whose = web_matches(email, domain, name)
            if whose:
                out.setdefault(
                    email,
                    {
                        "email": email,
                        "source": "web search",
                        "name": "",
                        "note": (hit.get("title") or "")[:160],
                        "where": hit.get("url") or "",
                        "own_domain": whose == "own",
                        "check": ""
                        if whose == "own"
                        else "A different domain from the website: check it is the same company.",
                    },
                )
    return list(out.values()), None


def usable(emails: list[dict]) -> bool:
    """Is there already an address worth writing to?"""
    return any(
        e["kind"] != "other"
        and not e.get("check")
        and (e.get("own_domain") or e["source"] in ("job posting", "your inbox"))
        for e in emails
    )


def tavily_left(api_key: str) -> int | None:
    """Searches left this month (asking costs nothing). None when Tavily does not say."""
    try:
        a = httpx.get("https://api.tavily.com/usage", headers={"Authorization": f"Bearer {api_key}"}, timeout=15).json()
        return max(0, int(a["account"]["plan_limit"] - a["account"]["plan_usage"]))
    except Exception:
        return None


# What a check can say. Dead addresses are never written to; "catch_all" and "unknown" mean the server would not say
DEAD = {"invalid", "disabled", "disposable", "inbox_full", "spamtrap", "do_not_mail"}
ZEROBOUNCE = "https://api-eu.zerobounce.net/v2"  # their EU servers; the key goes in the request body, never the URL


def zerobounce_verdict(status: str, sub: str) -> str | None:
    """ZeroBounce's status and sub_status as one of our verdicts. ZeroBounce files info@ or jobs@ under "do_not_mail";
    here a shared inbox is a good address, often the only one a company publishes."""
    if status == "valid":
        return "role_account" if sub.startswith("role_based") else "safe"
    if status == "invalid":
        return "inbox_full" if sub == "mailbox_quota_exceeded" else "invalid"
    if status == "do_not_mail":
        if sub == "role_based":
            return "role_account"
        if sub == "role_based_catch_all":
            return "catch_all"
        if sub in ("disposable", "mx_forward"):
            return "disposable"
        return "spamtrap" if sub == "possible_trap" else "do_not_mail"
    return {"catch-all": "catch_all", "unknown": "unknown", "spamtrap": "spamtrap", "abuse": "do_not_mail"}.get(status)


def verify(api_key: str, email: str) -> tuple[str | None, str | None]:
    """Does the mailbox exist? One ZeroBounce check. Returns (verdict, error)."""
    try:
        r = httpx.post(f"{ZEROBOUNCE}/validate", data={"api_key": api_key, "email": email, "timeout": 60}, timeout=75)
        body = r.json()
        status, sub = str(body.get("status") or "").lower(), str(body.get("sub_status") or "").lower()
    except httpx.HTTPError as e:
        return None, f"cannot reach ZeroBounce ({e.__class__.__name__})"
    except (ValueError, AttributeError):
        return None, f"ZeroBounce: HTTP {r.status_code}"
    verdict = zerobounce_verdict(status, sub)
    if r.status_code == 200 and verdict:
        return verdict, None
    # a wrong key and an empty balance both answer 200 with {"error": ...}
    return None, f"ZeroBounce: {str(body.get('error') or f'HTTP {r.status_code}')[:100]}"


def zerobounce_left(api_key: str) -> int | None:
    """Checks left (asking costs nothing). None when ZeroBounce does not say, which includes a wrong key (-1)."""
    try:
        left = int(httpx.post(f"{ZEROBOUNCE}/getcredits", data={"api_key": api_key}, timeout=15).json()["Credits"])
        return left if left >= 0 else None
    except Exception:
        return None


def hunter_kind(f: dict) -> str:
    """Hunter knows people's departments: HR and recruiting count as hiring addresses."""
    hr = f.get("department") == "hr" or re.search(
        r"recruit|talent|\bhr\b|human resources|people|campus", f.get("note", ""), re.I
    )
    return "hiring" if hr else kind(f["email"])


def hunter_entries(found: list[dict], domain: str) -> list[dict]:
    """Hunter results in the stored shape, hiring addresses first."""
    out = []
    for f in found:
        e = {
            "name": "",
            "note": "",
            "where": "",
            **f,
            "kind": hunter_kind(f),
            "own_domain": matches(f["email"], domain),
            "check": "",
        }
        e.pop("department", None)
        out.append(e)
    return sorted(out, key=lambda e: RANK[e["kind"]])


def hunter_left(api_key: str) -> int | None:
    """Searches left this month (asking costs nothing). None when Hunter does not say."""
    try:
        r = httpx.get("https://api.hunter.io/v2/account", params={"api_key": api_key}, timeout=15)
        req = r.json()["data"]["requests"]
        part = req.get("searches") or req.get("credits")
        return max(0, int(part["available"] - part["used"]))
    except Exception:
        return None


def _judged(found: list[dict], domain: str | None) -> list[dict]:
    """Raw finds with what `usable` needs to judge them."""
    return [{**f, "kind": kind(f["email"]), "own_domain": matches(f["email"], domain), "check": ""} for f in found]


def find(
    db: Session, user_id, company: Company, hunter_key: str | None = None, web_key: str | None = None, country: str = ""
) -> dict:
    domain = base_domain(company.website) or base_domain(company.careers_url)
    notes: list[str] = []
    terms: list[str] = []
    found: list[dict] = from_postings(db, company.id) + from_inbox(db, user_id, company.id, domain)
    if domain:
        site, pages, terms = from_website(company, domain)
        found += site
        notes.append(
            f"Read {len(pages)} page(s) of {domain}." if pages else f"Could not read {domain} (blocked or offline)."
        )
        if not usable(_judged(found, domain)):
            rendered, opened, more_terms = from_browser(company, domain)
            found += rendered
            terms = list(dict.fromkeys(terms + more_terms))
            if opened:
                notes.append(f"Opened {len(opened)} page(s) in a browser: {len(rendered)} address(es).")
        if hunter_key:
            h, err = from_hunter(hunter_key, domain)
            found += h
            notes.append(err or f"Hunter found {len(h)} address(es).")
    else:
        notes.append("This company has no website saved, so only postings and your inbox were searched.")
    web_at = None
    if web_key and not usable(_judged(found, domain)):
        hits, err = from_web(web_key, company.name, domain, country or company.country)
        found += hits
        notes.append(err or f"A web search found {len(hits)} address(es).")
        web_at = None if err else dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    merged: dict[str, dict] = {}
    for f in found:
        k = hunter_kind(f) if f["source"] == "hunter" else kind(f["email"])
        own = matches(f["email"], domain)
        check = ""
        if f["source"] == "web search":
            own, check = f["own_domain"], f["check"]
        elif f["source"] == "website" and k == "person":
            check = "Seen on the website: make sure it is a real person, not an example in a screenshot."
        elif f["source"] == "website" and not own:
            check = "Not the company's own domain: check who this is before writing."
        f = {"name": "", "note": "", "where": "", **f, "kind": k, "own_domain": own, "check": check}
        f.pop("department", None)
        if f["email"] in merged:  # keep the best source, but remember the others
            old = merged[f["email"]]
            old["also"] = sorted(set(old.get("also", [])) | {f["source"]})
            if SOURCE_RANK[f["source"]] < SOURCE_RANK[old["source"]]:
                merged[f["email"]] = {**f, "also": old["also"]}
            continue
        merged[f["email"]] = f
    emails = sorted(
        merged.values(),
        key=lambda f: (
            not f["own_domain"] and f["source"] != "job posting",
            bool(f["check"]),
            RANK[f["kind"]],
            SOURCE_RANK[f["source"]],
            f["email"],
        ),
    )
    q = (company.name or "").replace(" ", "%20")
    return {
        "domain": domain,
        "tech_terms": terms,
        **({"web_at": web_at} if web_at else {}),
        "emails": emails[:30],
        "notes": notes,
        "links": [
            {
                "label": "Recruiters on LinkedIn",
                "url": f"https://www.linkedin.com/search/results/people/?keywords=recruiter%20{q}",
            },
            {
                "label": "Engineering managers on LinkedIn",
                "url": f"https://www.linkedin.com/search/results/people/?keywords=engineering%20manager%20{q}",
            },
        ]
        + ([{"label": "Careers page", "url": company.careers_url}] if company.careers_url else []),
    }
