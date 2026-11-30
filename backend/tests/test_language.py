from app.crawler import scoring

DUTCH = "Jij vertaalt een complexe klantvraag naar een concreet ontwerp en weet dat te toetsen aan de gestelde omgevingseisen. Als Lead Engineer pak jij het technische en procesmatige projecten op voor onze klanten bij een groeiend bedrijf. Wij bieden een goede opleiding."
ENGLISH = "You will design and build the services that power our platform. We are looking for an engineer who works with the team and ships to production. Experience with Python is a plus."
GERMAN = "Wir suchen eine erfahrene Entwicklerin für unser Team. Sie arbeiten mit den Kunden und sind für die Planung der Projekte verantwortlich. Das ist eine Stelle mit viel Verantwortung und Ihre Aufgaben sind vielfältig."


def test_dutch_text_is_dutch_even_without_a_requirement_sentence():
    assert scoring.language("Lead Engineer E&I", DUTCH) == "dutch_required"


def test_english_text_stays_english_and_dutch_is_a_plus_is_kept():
    assert scoring.language("Backend Engineer", ENGLISH) == "english_ok"
    assert scoring.language("Backend Engineer", ENGLISH + " Dutch is a plus.") == "dutch_plus"


def test_german_is_not_english_either():
    assert scoring.language("Entwickler", GERMAN) == "non_english"


ITALIAN = "Siamo alla ricerca di una persona per il nostro team. Il lavoro si svolge presso la sede di Milano, con attività di analisi dei dati e della qualità. È richiesta esperienza nella gestione di progetti e conoscenza degli strumenti che usiamo."


def test_italian_text_is_not_english():
    assert scoring.language("Stage Data Reviewer", ITALIAN) == "non_english"
    assert (
        scoring.language("Junior Software Developer", ENGLISH + " Our office is in via della Moscova.") == "english_ok"
    )


def test_german_and_italian_internship_titles():
    for t in (
        "Praktikant Data Analyst (m/w/d)",
        "Pflichtpraktikum Softwareentwicklung",
        "Praktikantin Marketing",
        "Tirocinio in ambito IT",
        "Stagista sviluppatore",
    ):
        assert scoring.job_type(t) == "internship", t
    assert scoring.job_type("Software Engineer") == "job"


def test_german_and_italian_sites_get_their_own_paths_first():
    from app.crawler import discovery as d

    assert d.site_languages("https://example.de") == ["de"]
    assert d.site_languages("https://example.com", '<html class="x" lang="it-IT">') == ["it"]
    assert d.site_languages("https://example.nl", '<html lang="nl">') == []
    pages = d.student_pages("https://example.it", "<html></html>")
    assert "https://example.it/lavora-con-noi/stage" in pages and len(pages) <= d.STUDENT_MAX_PAGES
    assert any(u.endswith("/praktikum") for u in d.student_pages("https://example.de", ""))
    assert not any("praktikum" in u or "tirocin" in u for u in d.student_pages("https://example.nl", ""))


def test_find_careers_tries_the_local_path(monkeypatch):
    from app.crawler import discovery as d

    seen = []

    def fake(url, *a, **k):
        seen.append(url)
        return "<html>jobs</html>" if url == "https://example.it/lavora-con-noi" else None

    monkeypatch.setattr(d, "get", fake)
    monkeypatch.setattr(d, "sitemap_career_urls", lambda base: [])
    assert d.find_careers("https://example.it", "<html></html>")[0] == "https://example.it/lavora-con-noi"


def test_german_and_italian_job_links_without_team_or_training_pages():
    from app.crawler import discovery as d

    html = """<a href="/karriere/backend-42">Backend Entwickler (m/w/d)</a>
      <a href="/karriere/senior-java">Senior Java Entwickler</a>
      <a href="/lavora-con-noi/sviluppatore-python">Sviluppatore Python junior</a>
      <a href="/aktuell/data-9">Data Analyst (m/w/d)</a>
      <a href="/karriere/team">Unser Team</a>
      <a href="/karriere/duales-studium">Duales Studium</a>
      <a href="/karriere/benefits">Vorteile für alle</a>
      <a href="/karriere/praktikum">Praktikum bei uns</a>
      <a href="/lavora-con-noi/privacy">Informativa sulla privacy</a>
      <a href="/blog/engineer-story">Meet our engineer Anna</a>
      <a href="#stellen">Zu den Stellen (m/w/d)</a>"""
    titles = [j["title"] for j in d.generic_links(html, "https://example.de/karriere")]
    assert titles == [
        "Backend Entwickler (m/w/d)",
        "Senior Java Entwickler",
        "Sviluppatore Python junior",
        "Data Analyst (m/w/d)",
    ]


def test_the_list_behind_the_open_positions_link_is_read(monkeypatch):
    from app.crawler import discovery as d

    careers = """<a href="/posizioni-aperte/">Clicca qui e scopri le posizioni aperte</a>
      <a href="https://other-group.example/jobs">Stellenangebote</a><a href="#stellen">Zu den Jobs</a>"""
    assert d.openings_pages("https://example.it/lavora-con-noi/", careers) == ["https://example.it/posizioni-aperte/"]
    pages = {"https://example.it/posizioni-aperte/": '<a href="/posizioni-aperte/dev">Sviluppatore Java</a>'}
    monkeypatch.setattr(d, "get", lambda u, *a, **k: pages.get(u))
    assert [j["title"] for j in d.read_openings("https://example.it/posizioni-aperte/")[0]] == ["Sviluppatore Java"]


def test_sponsor_lists_and_work_mode_chips_are_not_postings():
    from app.crawler import dedupe
    from app.crawler import discovery as d

    page = "https://www.club.example/it/hr"
    assert not d.plausible_xhr_job("PIRELLI", "https://www.pirelli.com/tyres/it-it/auto/home", page)
    assert d.plausible_xhr_job("Data Analyst", "https://partner.example/x/1", page)
    assert d.plausible_xhr_job("Magazziniere", "https://jobs.club.example/p/9", page)
    assert d.plausible_xhr_job("Magazziniere", "https://other.example/jobs/9", page)
    assert dedupe.nav_label("Da remoto") and not dedupe.nav_label("Sviluppatore Java da remoto")
