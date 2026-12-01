"""Job domain classifier: which kind of work is this posting? Used to (a) keep only the domains you care about when storing, and (b) filter in search.

Rules look at the TITLE first (strong signal) and only then at the description/skills. First matching domain wins, so more specific domains come first."""

import re

from .student_terms import INTERN_RE

DOMAINS = (
    "mobile",
    "frontend",
    "backend",
    "fullstack",
    "software",
    "data",
    "devops",
    "security",
    "qa",
    "embedded",
    "design",
    "product",
    "other",
)


def _R(p):
    return re.compile(p, re.I)


TITLE_RULES = [
    (
        "mobile",
        _R(
            r"\b(ios|android|flutter|react[- ]native|swift(ui)?|kotlin|xamarin|app developer|mobile (app|apps|application|developer|engineer|dev|development|software|sdk|platform|team)|app[- ]?entwickl\w*|sviluppat\w+ (di )?(app|mobile))\b"
        ),
    ),
    ("security", _R(r"\b(security|cyber|pentest\w*|penetration|infosec|soc analyst|appsec|devsecops)\b")),
    (
        "devops",
        _R(
            r"\b(devops|sre|site reliability|platform engineer|infrastructure|cloud engineer|kubernetes|sysadmin|system administrator|release engineer|dev ?ops|systemadministrator\w*|sistemista)\b"
        ),
    ),
    (
        "data",
        _R(
            r"\b(data (engineer|scientist|analyst)|machine learning|\bml\b|\bai\b|llm|nlp|computer vision|deep learning|analytics|business intelligence|\bbi\b|mlops|data|daten(analyst|ingenieur|wissenschaftler)\w*|analista (dei )?dati)\b"
        ),
    ),
    (
        "qa",
        _R(
            r"\b(qa|quality assurance|test (engineer|automation|analyst)|tester|sdet|software[- ]?tester\w*|testautomatisier\w*)\b"
        ),
    ),
    ("embedded", _R(r"\b(embedded|firmware|fpga|hardware|robotics|plc|automotive software|c/c\+\+ engineer)\b")),
    ("design", _R(r"\b(ux|ui designer|ui/ux|product designer|interaction designer|ux researcher)\b")),
    ("product", _R(r"\b(product (manager|owner)|scrum master|project manager|delivery manager|agile coach)\b")),
    ("fullstack", _R(r"\b(full[- ]?stack)\b")),
    (
        "frontend",
        _R(
            r"\b(front[- ]?end|react|angular|vue|web developer|javascript|typescript|ui engineer|ui developer|web[- ]?entwickl\w*|sviluppat\w+ web)\b"
        ),
    ),
    (
        "backend",
        _R(
            r"\b(back[- ]?end|java|python|golang|\bgo\b|\.net|c#|php|ruby|rails|node(\.?js)?|scala|rust|api|server[- ]side)\b"
        ),
    ),
]
DESC_RULES = [
    ("mobile", _R(r"\b(ios|android|flutter|react native|swiftui|kotlin multiplatform)\b"), 3),
    ("frontend", _R(r"\b(react|angular|vue\.?js|svelte|css|html)\b"), 4),
    (
        "backend",
        _R(r"\b(spring|django|fastapi|express|rails|laravel|\.net core|microservices|postgres|rest api|grpc)\b"),
        4,
    ),
    ("devops", _R(r"\b(terraform|kubernetes|ci/cd|ansible|helm|aws|gcp|azure)\b"), 4),
    ("data", _R(r"\b(spark|airflow|dbt|pytorch|tensorflow|pandas|snowflake|etl)\b"), 3),
]


# German writes the role as one word ("Softwareentwickler"), Italian puts the noun first ("Sviluppatore Software"). "Entwickler" alone
# also names product or business developers, so only the software compounds count.
# a developer role named in German, Italian, French, Spanish, Portuguese or Polish; sectors.classify counts these as tech too
LOCAL_DEVELOPER = _R(
    r"\b(software|anwendungs|applikations)[- ]?(entwickl|programmier)\w*"
    r"|\b(software[- ]?architekt\w*|\w*informatiker\w*|anwendungsentwicklung)\b"
    r"|\bsviluppat(ore|rice|ori)\b(?! (commerciale|business|immobiliare))"
    r"|\b(programmator[ei]|programmatrice|analista programmatore|sviluppo (software|applicazioni)|ingegnere (del )?software)\b"
    r"|\b(d[ée]veloppeu(r|se)s?|desarrollador(a|es)?|programador(a|es)?|desenvolvedor(a|es)?|programista)\b"
    r"|\bd[ée]veloppement (logiciel|web|informatique)\b"
    r"|\b((web|app)[- ]?entwickl\w*|systemadministrator\w*|sistemista|daten(analyst|ingenieur|wissenschaftler)\w*)\b"
)
GENERIC = _R(r"\b(software (engineer|developer)|developer|programmer|engineer)\b|" + LOCAL_DEVELOPER.pattern)
# an internship often names the field only ("Praktikum IT / Software Development", "Stage Informatica")
IT_FIELD = _R(
    r"\b(software ?(development|engineering)|informatik|informatica|informatique|inform[aá]tica|programmazione|programmierung|ict)\b"
    r"|\bIT[- /](?=\w)|\bbusiness[ -]it\b"
)


def classify(title: str, desc: str = "", skills: list[str] | None = None) -> str:
    t = title or ""
    for name, rx in TITLE_RULES:
        if rx.search(t):
            return name
    hay = f"{(desc or '')[:3000]} {' '.join(skills or [])}"
    best, score = "other", 0
    for name, rx, need in DESC_RULES:
        n = len(set(m.lower() for m in rx.findall(hay)))
        if n >= need and n > score:
            best, score = name, n
    if best == "other" and (GENERIC.search(t) or (INTERN_RE.search(t) and IT_FIELD.search(t))):
        return "software"  # "Software Engineer" with no stack hint: general software role
    return best


def parse(csv: str) -> set[str]:
    """'mobile, backend' -> {'mobile','backend'} (unknown names are ignored; empty set = keep everything)."""
    return {d.strip().lower() for d in (csv or "").split(",") if d.strip().lower() in DOMAINS}
