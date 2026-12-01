"""Crawler speed settings, the IT-only default and the shortcuts that keep a full scan short."""

import pytest

from app.crawler import boards, domains, scoring, sectors
from app.services import perf_service


def test_focus_follows_the_profile_and_cv_not_a_global_default():
    from app.services import focus_service as fo

    secs, doms, ok = fo.signal({"titles": ["Mobile Developer"], "skills": ["Flutter", "Dart"]}, {})
    assert ok and "tech" in secs and "mobile" in doms and "software" in doms
    secs, doms, ok = fo.signal({"sectors": ["architecture"], "titles": ["Architect"]}, {})
    assert ok and "architecture" in secs and "tech" not in secs and not doms
    assert fo.signal({}, {})[2] is False  # nothing said yet -> no restriction
    secs, _, ok = fo.signal({}, {"experience": [{"title": "Backend Engineer"}], "skills": ["Python", "Postgres"]})
    assert ok and "tech" in secs  # the CV alone is enough


def test_google_jobs_is_gone():
    assert "google" not in boards.SITES and "google" not in boards.INFO


def test_speed_settings_are_validated_and_saved(client, make_user, db):
    h, _ = make_user("admin@example.com")
    r = client.get("/api/v1/admin/perf", headers=h)
    assert r.status_code == 200 and r.json()["browser_slots"] >= 1
    r = client.put(
        "/api/v1/admin/perf",
        json={
            "browser_slots": 99,
            "scan_threads": 0,
            "page_wait_ms": 100,
            "ats_first": False,
            "internship_pass": False,
        },
        headers=h,
    ).json()
    assert (
        r["browser_slots"] == perf_service.MAX_SLOTS
        and r["scan_threads"] == 1
        and r["page_wait_ms"] == 500
        and r["ats_first"] is False
    )
    assert (
        client.delete("/api/v1/admin/perf", headers=h).json()["browser_slots"]
        == perf_service.defaults()["browser_slots"]
    )


def test_only_admins_change_the_speed(client, make_user):
    h, _ = make_user("someone@example.com")
    assert client.put("/api/v1/admin/perf", json={"browser_slots": 2}, headers=h).status_code in (401, 403)


def test_scan_due_is_a_task_kind(client, make_user):
    h, _ = make_user("admin@example.com")
    assert client.post("/api/v1/admin/tasks", json={"kind": "scan_due"}, headers=h).status_code == 202


def test_a_student_page_does_not_turn_every_posting_into_an_internship():
    from app.crawler import discovery as d

    assert d.says_student("HBO/WO Internship Machine Learning Engineer", "https://x.nl/vacature/1/ml")
    assert d.says_student("Software Engineer", "https://x.nl/jobs/software-engineer-internship")
    for title in (
        "SRE Engineer",
        "Data Center Technician L1",
        "Sales Executive Data & AI",
        "International Account Lead",
    ):
        assert not d.says_student(title, "https://x.nl/students/jobs/12345"), title


@pytest.mark.parametrize(
    "title,kind",
    [
        ("Praktikum Softwareentwicklung (m/w/d)", "internship"),
        ("Pflichtpraktikum IT", "internship"),
        ("Werkstudentin Backend", "internship"),
        ("Abschlussarbeit Machine Learning", "internship"),
        ("Studentische Hilfskraft Softwareentwicklung", "internship"),
        ("Duales Studium Informatik", "internship"),
        ("Afstudeerstage Software Engineering", "internship"),
        ("Stagiair(e) ICT", "internship"),
        ("Tirocinio sviluppatore Java", "internship"),
        ("Tesi di laurea in informatica", "internship"),
        ("Alternance Développeur Web", "internship"),
        ("Prácticas desarrollador", "internship"),
        ("Becario de informática", "internship"),
        ("Estágio programador", "internship"),
        ("Staż programista Python", "internship"),
        ("IT Traineeprogramm", "traineeship"),
        ("Apprendistato sviluppatore", "traineeship"),
        ("Ausbildung Fachinformatiker", "traineeship"),
        ("Graduate Software Engineer", "traineeship"),
        ("International Sales Manager", "senior"),
        ("Internal Auditor", "job"),
        ("Ausbildungsleiter", "job"),
        ("Softwareentwickler", "job"),
    ],
)
def test_student_roles_in_european_languages(title, kind):
    assert scoring.job_type(title) == kind


@pytest.mark.parametrize(
    "title",
    [
        "Praktikum IT-Consulting / Software Development",
        "Werkstudent Informatik",
        "Stage Informatica",
        "Alternance Développeur",
        "Prácticas desarrollador",
        "Tirocinio ICT",
    ],
)
def test_student_roles_in_software_are_collected(title):
    assert sectors.classify(title) == "tech" and domains.classify(title) != "other"
