"""Draws docs/media/codebase.svg: how the code is organised (layers, modules, guardrails, scaling).
Run:  python3 docs/media/codebase.py   (helpers in infokit.py), then render the PNG (see README)."""

from infokit import arrow, card, chip, out, pill, save, t
from xml.sax.saxutils import escape

W, H = 1440, 1900
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def mono(x, y, s, size=12, fill="#334155", anchor="start", weight=600):
    out.append(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" font-family="{MONO}">{escape(s)}</text>'
    )


def bar(x, y, w, h, color, fill, name, what, note=None):
    """A layer: coloured name tab on the left, what it does, and a grey note on the right."""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{color}" stroke-width="2"/>')
    out.append(f'<rect x="{x}" y="{y}" width="190" height="{h}" rx="12" fill="{color}"/><rect x="{x + 170}" y="{y}" width="30" height="{h}" fill="{color}"/>')
    mono(x + 95, y + h / 2 + 5, name, 14, "#fff", "middle", 800)
    t(x + 214, y + h / 2 + 5, what, 14.5, 700, "#0f172a", "start")
    if note:
        t(x + w - 14, y + h / 2 + 5, note, 12.5, 600, "#64748b", "end")


out.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
t(60, 78, "AI Career Tracker", 46, 900, "#b91c1c", "start")
t(60, 128, "Codebase Structure", 46, 900, "#1d4ed8", "start")
t(62, 158, "layers  ·  modules by feature  ·  rules that are tested  ·  scaling by adding workers", 15, 600, "#475569", "start")

# ------------------------------------------------------------------ A: layers
card(60, 220, 1320, 440, "#1d4ed8", "#eff6ff", "A · Backend: a request goes down the layers, nothing calls upwards", "#1d4ed8")
layers = [
    ("api/v1", "#7c3aed", "#f5f3ff", "HTTP only: path, parameters, who may call, rate limits", "19 routers · 167 endpoints"),
    ("schemas", "#be185d", "#fdf2f8", "Request bodies and documented response shapes", "strict, extra fields refused"),
    ("usecases", "#b45309", "#fffbeb", "What one endpoint does: rules, order of steps, the commit", "19 modules"),
    ("services", "#0e7490", "#ecfeff", "Domain logic shared with the worker: search, ingest, scoring, mail", "35 modules"),
    ("repositories", "#15803d", "#f0fdf4", "Every database query; they never commit", "21 modules"),
    ("models", "#64748b", "#f8fafc", "SQLAlchemy tables, Alembic migrations", "25 tables · 19 migrations"),
]
for i, (n, c, f, w, note) in enumerate(layers):
    bar(84, 272 + i * 56, 900, 46, c, f, n, w, note)
    if i < len(layers) - 1:
        arrow([(534, 319 + i * 56), (534, 327 + i * 56)], "gray", dash=False)
# subsystems that sit beside the stack
out.append('<rect x="1012" y="272" width="344" height="326" rx="14" fill="#fffbeb" stroke="#a16207" stroke-width="2" stroke-dasharray="7 6"/>')
t(1184, 302, "Own subsystems", 15, 800, "#a16207")
for i, (n, d) in enumerate(
    [("crawler/", "reads employers' pages, ATS adapters"), ("workers/", "task queue, scheduler, heartbeat"), ("cvtools/", "CV parsing, LaTeX layouts, PDF")]
):
    y = 330 + i * 78
    out.append(f'<rect x="1028" y="{y}" width="312" height="62" rx="10" fill="#fff" stroke="#a16207" stroke-opacity=".5"/>')
    mono(1044, y + 26, n, 14, "#a16207", "start", 800)
    t(1044, y + 48, d, 12.5, 600, "#475569", "start")
chip(1184, 574, "the worker calls services + repositories", "#fef3c7", size=11.5)
chip(534, 624, "core/: config · database · errors · request ids and safe logs", "#dbeafe", size=12)

# ------------------------------------------------------------------ B: modules by feature
card(60, 710, 1320, 410, "#0e7490", "#ecfeff", "B · Modular by feature: the same name from the screen down to the table", "#0e7490")
cols = [("web screens", 90, "#1d4ed8"), ("api/v1", 330, "#7c3aed"), ("usecases", 560, "#b45309"), ("repositories", 790, "#15803d"), ("what it owns", 1040, "#64748b")]
for name, x, c in cols:
    pill(x + 85, 770, name, c, size=13)
rows = [
    ("features/jobs", "jobs.py", "jobs.py", "jobs.py · search.py", "postings, search, filters"),
    ("features/cv", "cv.py · cv_tailor.py", "cv.py · cv_tailor.py", "docs.py", "CV Studio, tailoring"),
    ("features/inbox", "mail.py", "mail.py", "mail.py", "Gmail, classified replies"),
    ("features/track", "track.py", "track.py", "tracking.py · pipeline.py", "pipeline, reminders"),
    ("features/fit", "fit.py", "fit.py", "fit.py", "AI fit score"),
    ("features/admin", "admin.py · tasks.py", "admin.py · tasks.py", "crawl.py · queue.py", "crawler, tasks, policy"),
]
for i, r in enumerate(rows):
    y = 796 + i * 48
    out.append(f'<rect x="80" y="{y}" width="1280" height="40" rx="9" fill="#fff" stroke="#0e7490" stroke-opacity=".35"/>')
    for (name, x, c), s in zip(cols, r):
        mono(x + 4, y + 25, s, 12.5, c if name != "what it owns" else "#475569", "start", 700)
chip(720, 1098, "adding an endpoint = one file in each column: schema, query, behaviour, route, test", "#cffafe", size=12)

# ------------------------------------------------------------------ C: guardrails
card(60, 1160, 640, 360, "#be185d", "#fdf2f8", "C · Rules that are tested, not just written down", "#be185d")
rules = [
    ("test_architecture.py", "layers: no queries outside repositories, no web code below api/", "#7c3aed"),
    ("contracts.py", "every 2xx answer in every test matches its documented model", "#be185d"),
    ("Ruff · ESLint · Prettier", "one style for 24,000 lines of Python and the web app", "#b45309"),
    ("architecture.test.ts", "screens call the server only through a feature's api.ts", "#1d4ed8"),
    ("CI on every push", "lint + format + 335 backend + 42 web tests, real Postgres", "#15803d"),
]
for i, (a, b, c) in enumerate(rules):
    y = 1208 + i * 60
    out.append(f'<rect x="80" y="{y}" width="600" height="50" rx="9" fill="#fff" stroke="{c}" stroke-opacity=".5"/><rect x="80" y="{y}" width="190" height="50" rx="9" fill="{c}"/>')
    mono(175, y + 30, a, 12, "#fff", "middle", 800)
    t(282, y + 30, b, 12, 600, "#0f172a", "start")

# ------------------------------------------------------------------ D: web
card(740, 1160, 640, 360, "#1d4ed8", "#eff6ff", "D · Web app: React + TypeScript, one folder per feature", "#1d4ed8")
tree = [
    ("features/<name>/api.ts", "every server call, type and query hook", "#1d4ed8"),
    ("features/<name>/*.tsx", "screens and components, no direct API calls", "#7c3aed"),
    ("shared/", "API client, UI pieces, helpers used by several features", "#0e7490"),
    ("app/", "shell and routing; each page loads on demand", "#b45309"),
]
for i, (a, b, c) in enumerate(tree):
    y = 1212 + i * 62
    out.append(f'<rect x="760" y="{y}" width="600" height="52" rx="9" fill="#fff" stroke="{c}" stroke-opacity=".5"/><rect x="760" y="{y}" width="215" height="52" rx="9" fill="{c}"/>')
    mono(867, y + 31, a, 12.5, "#fff", "middle", 800)
    t(988, y + 31, b, 12, 600, "#0f172a", "start")
chip(1060, 1478, "14 features · Flutter app in its own repo, same API", "#dbeafe", size=12)

# ------------------------------------------------------------------ E: scaling
card(60, 1560, 1320, 300, "#15803d", "#f0fdf4", "E · Scales by adding processes, not by rewriting", "#15803d")
steps = [
    (110, "API", "#7c3aed", ["JWT sign-in, no session", "state lives in Postgres"]),
    (390, "Postgres", "#15803d", ["tasks table = the queue", "GIN + HNSW indexes"]),
    (670, "Worker × N", "#b45309", ["./run.sh worker, again", "each takes its own task"]),
    (950, "One lead", "#be185d", ["idle workers elect one", "scheduler: no double scans"]),
]
for x, name, c, sub in steps:
    out.append(f'<rect x="{x}" y="1618" width="240" height="120" rx="12" fill="#fff" stroke="{c}" stroke-width="2"/><rect x="{x}" y="1618" width="240" height="32" rx="12" fill="{c}"/><rect x="{x}" y="1636" width="240" height="14" fill="{c}"/>')
    t(x + 120, 1640, name, 14, 800, "#fff")
    for i, s in enumerate(sub):
        t(x + 120, 1684 + i * 22, s, 12.5, 600, "#334155")
for x in (352, 632, 912):
    arrow([(x, 1678), (x + 36, 1678)], "gray", dash=False)
chip(230, 1780, "Docker: db · api · worker", "#dcfce7", size=12)
chip(510, 1780, "claim = advisory lock + oldest task", "#dcfce7", size=12)
chip(790, 1780, "up to 40 company scans at once per worker", "#dcfce7", size=12)
chip(1070, 1780, "pause · resume · stop from the UI", "#dcfce7", size=12)
chip(720, 1826, "Free demo on Render + Neon, or your own machine with ./setup.sh", "#bbf7d0", size=12)
# a fourth lane on the right: what the worker count changes
out.append('<rect x="1214" y="1618" width="146" height="120" rx="12" fill="#fff" stroke="#0891b2" stroke-width="2"/>')
t(1287, 1660, "Same code", 14, 800, "#0891b2")
t(1287, 1684, "1 worker or 10:", 12.5, 600, "#334155")
t(1287, 1706, "only speed changes", 12.5, 600, "#334155")

save("codebase.svg", W, H)
