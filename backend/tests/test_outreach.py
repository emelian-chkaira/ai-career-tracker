"""Outreach: addresses are found and filtered honestly, the user's preferences set the search, and nothing is sent twice."""

import datetime as dt

import httpx
import pytest
from sqlalchemy import select

from app.crawler import discovery
from app.models import Company, Job, JobEvent, MailAccount, UserOutreach
from app.services.outreach import finder, listing, mailer, runs, sending, store, tasks

PDF = b"%PDF-1.4 test"


def entry(email, kind, **kw):
    return {"email": email, "kind": kind, "source": "website", "own_domain": True, "check": "", "name": "", **kw}


def test_extract_reads_every_spelling_and_drops_what_nobody_should_write_to():
    cf = "".join(f"{b:02x}" for b in [0x42] + [ord(c) ^ 0x42 for c in "jobs@firma.nl"])
    page = f"""Mail <a href="mailto:Stage%40firma.nl?subject=Hi">us</a>, or hr [at] firma [dot] nl.
      <span data-cfemail="{cf}">[email protected]</span> logo@2x.png noreply@firma.nl privacy@firma.nl
      jan.de.vries@firma.nl info@firma.nl someone@example.com"""
    got = set(finder.extract(page))
    assert {"stage@firma.nl", "hr@firma.nl", "jobs@firma.nl", "jan.de.vries@firma.nl", "info@firma.nl"} <= got
    assert not {"noreply@firma.nl", "privacy@firma.nl", "someone@example.com"} & got
    assert not any(e.endswith(".png") for e in got)


def test_kinds_domains_and_whose_address_it_is():
    junk = "your@mail.com 5e227d5a9db847db9597d931c0ea0774@exceptions.firma.nl erecruiting@firma.nl"
    assert finder.extract(junk) == ["erecruiting@firma.nl"] and finder.kind("erecruiting@firma.nl") == "hiring"
    assert [finder.kind(f"{x}@x.nl") for x in ("recruitment", "werkenbij", "region-stagebureau")] == ["hiring"] * 3
    assert finder.kind("info@x.nl") == "general" and finder.kind("ben.walker1@x.nl") == "person"
    assert finder.base_domain("https://www.careers.acme.co.uk/jobs") == "acme.co.uk"
    assert finder.matches("hr@mail.firma.nl", "firma.nl") and not finder.matches("hr@acme.com", "firma.nl")
    assert finder.web_matches("hr@apollotyres.com", "apollotyres.nl", "Apollo Tyres") == "own"
    assert finder.web_matches("jobs@daftrucks.com", "daf.com", "DAF") == "check"
    assert finder.web_matches("careers@utwente.nl", "apollotyres.nl", "Apollo Tyres") is None
    assert finder.tech_terms("<script>var software=1</script><p>Fresh flowers, we deliver it today</p>") == []
    assert finder.tech_terms("<h1>We build software for developers</h1>") == ["software", "developers"]


def test_one_address_is_picked_and_doubtful_ones_never():
    emails = [
        entry("info@x.nl", "general"),
        entry("jan.jansen@x.nl", "person", check="make sure"),
        entry("jobs@x.nl", "hiring"),
    ]
    assert listing.pick(emails) == "jobs@x.nl"
    assert listing.pick(emails[:2]) == "info@x.nl"
    assert listing.pick([entry("a1@other.com", "general", own_domain=False)]) is None
    assert listing.pick([entry("office.austria@x.com", "general"), entry("info-at@x.com", "general")], "NL") is None
    assert listing.pick([entry("hr.dataprivacy@x.com", "hiring")]) is None
    agency = entry("agency-x@agency.es", "other", own_domain=False, source="job posting") | {"kind": "general"}
    assert listing.pick([agency], "NL") is None and listing.pick([agency], "ES")
    assert listing.pick([entry("bob.boss@x.nl", "person", source="hunter")]) is None


def test_greeting_filling_and_brackets():
    assert listing.greeting("Acme B.V.", entry("jobs@x.nl", "hiring")) == "Dear Acme team,"
    assert listing.greeting("Acme", entry("jan.de.vries@x.nl", "person")) == "Hello,"
    named = entry("a.b@x.nl", "person", source="your inbox", name="Anna Bakker")
    assert listing.greeting("Acme", named) == "Dear Anna,"
    tpl = {"subject": "At {company}", "body": "{greeting}\n{role_line} {my_name}"}
    assert listing.render(tpl, "Acme GmbH", None, None, "Sam") == {
        "subject": "At Acme",
        "body": "Dear Acme team,\n Sam",
    }
    assert listing.problems({"subject": "hi {name}", "body": "ok"}) == ["Unknown placeholder {name}"]
    default = listing.default_template({"skills": ["Python", "SQL"]})
    assert "Python, SQL" in default["body"] and "Fill in [start month and length]" in listing.problems(default)
    assert listing.default_template({"job_types": ["job"]})["subject"].startswith("Application")
    assert listing.tech_evidence(2, None, []) == "2 tech vacancies seen"
    assert listing.tech_evidence(0, "A holiday park", ["software"]) == ""


def test_filters_follow_the_job_preferences():
    got = listing.preferred_filters(
        {"countries": ["NL"], "cities": ["Delft", "Utrecht"], "sectors": ["tech"], "sponsor_needed": True}
    )
    assert got["countries"] == ["NL"] and got["city"] == "Delft, Utrecht"
    assert got["tech_only"] and got["sponsors_only"] and not got["sectors"] and not got["internships_only"]
    other = listing.preferred_filters({"sectors": ["architecture"], "job_types": ["internship"], "regions": ["dach"]})
    assert other["sectors"] == ["architecture"] and other["internships_only"] and not other["tech_only"]
    assert "DE" in other["countries"]


def test_advert_addresses_and_hunter_departments():
    ads = [
        ("Datapas", {"title": "Software Engineer Intern", "description": "Mail werk@datapas.nl", "url": "u1"}),
        ("Hotel", {"title": "Night receptionist", "description": "Mail jobs@hotel.nl", "url": "u2"}),
    ]
    assert list(runs.from_adverts(ads, ["tech"])) == ["Datapas"]
    assert set(runs.from_adverts(ads, [])) == {"Datapas", "Hotel"}
    got = finder.hunter_entries(
        [{"email": "bob.b@x.nl", "source": "hunter"}, {"email": "ann.a@x.nl", "source": "hunter", "department": "hr"}],
        "x.nl",
    )
    assert [(g["email"], g["kind"]) for g in got] == [("ann.a@x.nl", "hiring"), ("bob.b@x.nl", "person")]


def test_message_with_pdf_and_reply_headers():
    m = mailer.build("me@gmail.com", "Me", "hr@firma.nl", "Internship", "Hello", ("CV.pdf", PDF), "<abc@mail>")
    assert m["In-Reply-To"] == "<abc@mail>" and m["To"] == "hr@firma.nl"
    assert next(m.iter_attachments()).get_filename() == "CV.pdf"


def test_a_browser_reads_the_contact_page_when_javascript_builds_it(monkeypatch):
    pages = {
        "https://spa.nl": '<a href="/over">About</a><a href="/contact">Contact</a><p>We build software for developers</p>',
        "https://spa.nl/contact": "<p>Apply: jobs@spa.nl</p>",
    }
    opened = []

    def render(url, user_agent, allow):
        opened.append(url)
        return (url, pages[url]) if url in pages else None

    monkeypatch.setattr(discovery, "render_html", render)
    monkeypatch.setattr(finder._Site, "allowed", lambda self, url: True)
    found, read, terms = finder.from_browser(Company(name="Spa", website="https://spa.nl"), "spa.nl")
    assert [f["email"] for f in found] == ["jobs@spa.nl"] and found[0]["where"] == "https://spa.nl/contact"
    assert opened == ["https://spa.nl", "https://spa.nl/contact"] and len(read) == 2 and "software" in terms
    assert not finder._public("file:///etc/passwd")


def test_answers_include_separate_emails_and_tell_automatic_ones_apart(monkeypatch):
    def mail(mid, sender, subject, thread="t1", **headers):
        pairs = {"From": sender, "Subject": subject, **headers}
        payload = {"headers": [{"name": k, "value": v} for k, v in pairs.items()]}
        return {"id": mid, "threadId": thread, "internalDate": mid[1:] + "000", "payload": payload}

    thread = [mail("m1", "Me <me@gmail.com>", "Internship"), mail("m2", "mailer-daemon@googlemail.com", "Failure")]
    others = {
        "m3": mail("m3", "Ann <ann@mail.alpha.nl>", "Your question", "t2"),
        "m4": mail("m4", "Bo <bo@alpha.nl>", "Automatic reply: Internship", "t3"),
        "m5": mail("m5", "no-reply@alpha.nl", "Your application", "t4"),
    }
    asked = {}

    def get(path, token, **params):
        if path.startswith("/threads/"):
            return {"messages": thread}
        if path == "/messages":
            asked.update(params)
            return {"messages": [{"id": i} for i in others]}
        return others[path.rsplit("/", 1)[-1]]

    monkeypatch.setattr(mailer.gm, "access_token", lambda t: "token")
    monkeypatch.setattr(mailer.gm, "_get", get)
    found = mailer.answers("r", "t1", "jobs@careers.alpha.nl", dt.datetime(2026, 1, 1, tzinfo=dt.UTC), "me@gmail.com")
    assert [a["kind"] for a in found] == ["bounce", "reply", "auto", "auto"]
    assert asked["q"].startswith("from:alpha.nl after:")
    assert mailer.sender_filter("jan@gmail.com") == "jan@gmail.com"


# ------------------------------------------------------------------ through the API, with every outside service faked
@pytest.fixture()
def outbox(monkeypatch):
    """Fakes the websites, Gmail and the lookup services; -> the addresses written to."""
    sent: list[str] = []

    def site(company, domain):
        found = [] if "silent" in domain else [{"email": f"jobs@{domain}", "source": "website", "where": "/jobs"}]
        return found, ["/"], ["software", "cloud"]

    def deliver(token, msg, thread=None):
        sent.append(msg["To"])
        return {"id": f"m{len(sent)}", "threadId": f"t{len(sent)}", "header_id": "<x@mail>", "draft_id": "d1"}

    monkeypatch.setattr(finder, "from_website", site)
    monkeypatch.setattr(finder, "from_browser", lambda company, domain: ([], [], []))
    monkeypatch.setattr(mailer, "send", deliver)
    monkeypatch.setattr(mailer, "draft", deliver)
    answer = {
        "from": "hr@alpha.nl",
        "subject": "Hello",
        "at": "2026-01-01T10:00:00+00:00",
        "kind": "reply",
        "link": "x",
    }
    monkeypatch.setattr(mailer, "answers", lambda *a: [answer])
    monkeypatch.setattr(sending, "unseal", lambda v: "token")
    monkeypatch.setattr(runs, "SEND_SPACING", (0, 0))
    monkeypatch.setattr(finder, "verify", lambda key, email: ("safe", None))
    monkeypatch.setattr(finder, "from_web", lambda key, name, domain, country="": ([], None))
    monkeypatch.setattr(finder, "from_hunter", lambda key, domain: ([], None))
    names = {"hunter": "Hunter.io", "tavily": "Tavily", "zerobounce": "ZeroBounce"}
    monkeypatch.setattr("app.usecases.outreach_campaign.SERVICES", {s: (n, lambda k: 5) for s, n in names.items()})
    return sent


def wait(user_id):
    tasks.TASKS[str(user_id)]["_thread"].join(timeout=20)
    return tasks.current(user_id)


def seed(db):
    a = Company(name="Alpha Software", website="https://alpha.nl", country="NL", city="Delft")
    b = Company(name="Silent Labs", website="https://silent.nl", country="NL", city="Delft")
    c = Company(name="Berlin Co", website="https://berlin.de", country="DE")
    db.add_all([a, b, c])
    db.flush()
    job = Job(
        company_id=a.id,
        title="Backend Intern",
        url="https://alpha.nl/j/1",
        job_type="internship",
        domain="backend",
        country="NL",
        countries=["NL"],
    )
    db.add(job)
    db.commit()
    return a, b, c, job


def test_campaign_from_preferences_to_sent_once(client, db, make_user, outbox):
    headers, session = make_user()
    uid = session["user"]["id"]
    a, b, _, job = seed(db)
    client.put("/api/v1/auth/profile", json={"countries": ["NL"], "sectors": ["tech"]}, headers=headers)

    def get(path, **kw):
        r = client.get(f"/api/v1/outreach{path}", headers=headers, **kw)
        assert r.status_code == 200, r.text
        return r.json()

    def post(path, body=None, code=200):
        r = client.post(f"/api/v1/outreach{path}", json=body, headers=headers)
        assert r.status_code == code, r.text
        return r.json()

    options = get("/campaign/options")
    assert options["preferred"]["countries"] == ["NL"] and options["preferred"]["tech_only"]
    filters = options["preferred"]
    assert post("/campaign/match", filters)["total"] == 2
    # a company based elsewhere stays out, even with an opening in the chosen country
    abroad = db.scalar(select(Company).where(Company.name == "Berlin Co"))
    db.add(
        Job(
            company_id=abroad.id,
            title="Intern",
            url="https://berlin.de/nl",
            country="NL",
            countries=["NL"],
            status="open",
        )
    )
    db.commit()
    assert post("/campaign/match", filters)["total"] == 2
    post("/campaign/search", {**filters, "limit": 10})
    assert wait(uid)["done"] == 2
    listed = get("/campaign/list")
    rows = {r["company"]: r for r in listed["rows"]}
    assert rows["Alpha Software"]["to"] == "jobs@alpha.nl" and rows["Alpha Software"]["intern_title"]
    assert rows["Silent Labs"]["status"] == "no address" and listed["web_waiting"] == 1
    assert listed["filters"]["countries"] == ["NL"] and listed["problems"]

    # a search cut off before it reached a company can still be finished, even with nothing new left to match
    with store.edit(uid) as d:
        del d["contacts"][str(b.id)]
    left = post("/campaign/match", filters)
    assert (left["total"], left["unsearched"]) == (0, 1)
    post("/campaign/search", {**filters, "limit": 2000})
    assert wait(uid)["done"] == 1 and post("/campaign/match", filters)["unsearched"] == 0

    # nothing leaves while the text still has a [bracket], no Gmail or no CV
    run = {"mode": "send", "company_ids": [a.id, b.id]}
    assert "not ready" in post("/campaign/run", run, 400)["detail"]
    text = {
        "subject": "Internship at {company}",
        "body": "{greeting}\n\nI would like to join you.{role_line}\n{my_name}",
    }
    r = client.put("/api/v1/outreach/campaign/template", json=text, headers=headers)
    assert r.json()["problems"] == []
    assert "Gmail" in post("/campaign/run", run, 400)["detail"]
    db.add(MailAccount(user_id=uid, provider="gmail", label="g", host="gmail", username="me@gmail.com", secret_enc="x"))
    db.commit()
    assert "CV" in post("/campaign/run", run, 400)["detail"]
    assert client.put("/api/v1/outreach/cv?name=me.pdf", content=b"nope", headers=headers).status_code == 400
    assert client.put("/api/v1/outreach/cv?name=me.pdf", content=PDF, headers=headers).status_code == 200
    assert get("/status")["cv_file"] == {"name": "me.pdf", "size": len(PDF)}
    assert "Backend Intern" in get(f"/campaign/preview/{a.id}")["body"]

    post("/campaign/run", run)
    assert "1 e-mail(s) sent" in wait(uid)["note"] and outbox == ["jobs@alpha.nl"]
    assert "Nothing to send" in post("/campaign/run", run, 400)["detail"]
    one = {"company_id": a.id, "to": "jobs@alpha.nl", "subject": "Again", "body": "x" * 50, "job_id": job.id}
    assert "follow-up" in post("/send", one, 409)["detail"]
    sent = post("/send", {**one, "force": True})
    assert sent["from"] == "me@gmail.com" and sent["attached_cv"]
    assert db.scalar(select(JobEvent.title).where(JobEvent.job_id == job.id)) == "You wrote to jobs@alpha.nl"

    assert post("/check-replies")["replied"] == 2
    assert get("/messages")[0]["replied"]
    assert get("/companies")[0]["name"] == "Alpha Software"
    assert get("/companies", params={"q": "silent"})[0]["outreach"]["found"] == 0
    detail = get(f"/companies/{a.id}")
    assert detail["jobs"][0]["title"] == "Backend Intern" and len(detail["messages"]) == 2
    export = client.get("/api/v1/me/export", headers=headers).json()["outreach"]
    assert len(export["messages"]) == 2 and "_enc" not in str(export["settings"])
    assert client.delete(f"/api/v1/outreach/messages/{sent['id']}", headers=headers).status_code == 204


def test_keys_are_sealed_services_run_and_the_list_clears(client, db, make_user, outbox):
    headers, session = make_user()
    uid = session["user"]["id"]
    a, b, _, _ = seed(db)

    def post(path, body=None, code=200):
        r = client.post(f"/api/v1/outreach{path}", json=body, headers=headers)
        assert r.status_code == code, r.text
        return r.json()

    assert "Tavily" in post("/campaign/web", {}, 400)["detail"]
    keys = {"tavily_key": "k-tavily", "zerobounce_key": "k-zerobounce", "hunter_key": "k-hunter", "daily_cap": 5}
    assert client.put("/api/v1/outreach/settings", json=keys, headers=headers).status_code == 200
    saved = db.get(UserOutreach, uid).data["settings"]
    assert "k-tavily" not in str(saved) and saved["tavily_key_enc"]
    assert store.key(uid, "tavily") == "k-tavily"
    status = client.get("/api/v1/outreach/status", headers=headers).json()
    assert status["web"] and status["checker"] and status["hunter"] and status["daily_cap"] == 5
    assert "k-tavily" not in str(status)
    for service in ("web", "check", "hunter"):
        assert client.get(f"/api/v1/outreach/campaign/{service}", headers=headers).json() == {"key": True, "left": 5}

    post("/campaign/search", {"countries": ["NL"], "limit": 10})
    wait(uid)
    for path, body in (("/campaign/check", None), ("/campaign/hunter", {}), ("/campaign/web", {})):
        r = client.post(f"/api/v1/outreach{path}", json=body, headers=headers)
        assert r.status_code in (200, 400), r.text
        if r.status_code == 200:
            wait(uid)
    task = client.get("/api/v1/outreach/campaign/task", headers=headers).json()["task"]
    assert not task["running"]
    assert post("/campaign/task/stop") == {"ok": True}

    found = post(f"/companies/{b.id}/find", {"hunter": False})
    assert found["emails"] == []
    added = post(f"/companies/{b.id}/contacts", {"email": "Rita@silent.nl", "name": "Rita"})
    assert added["emails"][0]["email"] == "rita@silent.nl"
    r = client.put(f"/api/v1/outreach/campaign/list/{b.id}", json={"to": "rita@silent.nl"}, headers=headers)
    assert r.status_code == 200
    assert client.delete("/api/v1/outreach/campaign/list?only_empty=true", headers=headers).status_code == 200
    assert client.delete("/api/v1/outreach/campaign/list", headers=headers).status_code == 200
    assert client.get("/api/v1/outreach/campaign/list", headers=headers).json()["rows"] == []
    assert client.delete("/api/v1/outreach/cv", headers=headers).status_code == 204


def test_draft_needs_a_cv_and_adverts_are_off_unless_the_server_allows(client, db, make_user):
    headers, _ = make_user()
    a, _, _, _ = seed(db)
    r = client.post("/api/v1/outreach/draft", json={"company_id": a.id}, headers=headers)
    assert r.status_code == 400 and "CV Studio" in r.json()["detail"]
    options = client.get("/api/v1/outreach/campaign/adverts?country=NL", headers=headers).json()
    assert "CAREERS_OUTREACH_ADVERTS" in options["unavailable"] and options["words"]
    run = {"country": "NL", "words": ["stage"]}
    assert client.post("/api/v1/outreach/campaign/adverts", json=run, headers=headers).status_code == 400


def test_outreach_needs_a_signed_in_user(client):
    for path in ("status", "messages", "campaign/list"):
        assert client.get(f"/api/v1/outreach/{path}").status_code == 401


def test_follow_up_is_due_after_a_week():
    old = (dt.datetime.now(dt.UTC) - dt.timedelta(days=8)).isoformat()
    m = {"id": "1", "company_id": 1, "company": "A", "to": "a@b.nl", "subject": "s", "body": "b", "status": "sent"}
    assert sending.view(m | {"created_at": old, "sent_at": old})["follow_up_due"]


def test_a_mail_link_is_not_a_page_to_visit():
    page = '<a href="mailto:Contact@alpha.nl">Contact</a> <a href="tel:+31">Contact</a> <a href="/contact">Contact</a>'
    assert finder._hinted_links(page, "https://alpha.nl/") == ["https://alpha.nl/contact"]
    site = finder._Site()
    assert not site.allowed("mailto:Contact@alpha.nl") and not site.allowed("alpha.nl/jobs")
    site.c.close()


def test_zerobounce_answers(monkeypatch):
    """Shared inboxes stay usable although ZeroBounce files them under "do_not_mail"; the key never goes in the URL."""
    asked = []

    def answer(body):
        def post(url, data, timeout):
            asked.append(url)
            return httpx.Response(200, json=body)

        monkeypatch.setattr(finder.httpx, "post", post)
        return finder.verify("k-secret", "jobs@alpha.nl")

    assert answer({"status": "do_not_mail", "sub_status": "role_based"}) == ("role_account", None)
    assert answer({"status": "do_not_mail", "sub_status": "toxic"}) == ("do_not_mail", None)
    assert answer({"status": "invalid", "sub_status": "mailbox_not_found"}) == ("invalid", None)
    assert answer({"status": "catch-all", "sub_status": ""}) == ("catch_all", None)
    verdict, error = answer({"error": "Invalid API key or your account ran out of credits"})
    assert verdict is None and "ran out of credits" in error
    assert not any("k-secret" in url for url in asked)
