<h1 align="center"><img src="docs/media/title.svg" width="100%" alt="AI Career Tracker: jobs and internships, with IND recognised sponsor badges for the Netherlands, straight from the source, from employers' own career pages and optional LinkedIn, Indeed, Glassdoor and Bayt searches"></h1>

<p align="center">An open-source job-search platform: a FastAPI and PostgreSQL backend, a React web app, a Flutter mobile app and a crawler that reads employers' own career pages. Jobs are matched to your CV, your CV is tailored per job, your inbox moves your applications, and you can write to companies from your own Gmail.</p>

<p align="center">
  <a href="https://ai-career-tracker-gmwn.onrender.com"><img src="https://img.shields.io/badge/▶_Live_demo-0d6b63?style=for-the-badge&logo=render&logoColor=white" alt="Live demo"></a>
  <a href="https://emelianchkaira.netlify.app"><img src="https://img.shields.io/badge/Portfolio-1f5c9e?style=for-the-badge&logo=netlify&logoColor=white" alt="Portfolio website"></a>
</p>

<p align="center">
  <a href="https://github.com/emelian-chkaira/ai-career-tracker/actions/workflows/backend.yml"><img src="https://github.com/emelian-chkaira/ai-career-tracker/actions/workflows/backend.yml/badge.svg?branch=main" alt="Backend CI"></a>
  <a href="https://github.com/emelian-chkaira/ai-career-tracker/actions/workflows/frontend.yml"><img src="https://github.com/emelian-chkaira/ai-career-tracker/actions/workflows/frontend.yml/badge.svg?branch=main" alt="Frontend CI"></a>
  <img src="https://img.shields.io/badge/tests-355_backend_+_43_frontend-15803d" alt="Tests">
  <img src="https://img.shields.io/badge/licence-MIT-6e7681" alt="MIT">
  <img src="https://img.shields.io/badge/deployed_on-Render-46E3B7?logo=render&logoColor=white" alt="Deployed on Render">
  <img src="https://img.shields.io/badge/database-Neon_Postgres-00E599?logo=postgresql&logoColor=white" alt="Neon Postgres">
  <br>
  <img src="https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/pgvector-336791" alt="pgvector">
  <img src="https://img.shields.io/badge/Playwright-2EAD33?logo=playwright&logoColor=white" alt="Playwright">
  <img src="https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB" alt="React">
  <img src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/Flutter-02569B?logo=flutter&logoColor=white" alt="Flutter">
  <img src="https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white" alt="Docker">
</p>

<p align="center"><img src="docs/media/demo.gif" width="860" alt="45-second tour of AI Career Tracker"><br><sub>▶ 45-second tour · <a href="docs/media/demo.mp4">full quality (MP4)</a> · the live demo opens with one click, no sign-up, on free hosting (the first visit can take a minute)</sub></p>

<p align="center"><a href="#-new-in-14-outreach">New: Outreach</a> · <a href="#%EF%B8%8F-the-diagrams">Diagrams</a> · <a href="#-what-we-achieved">Highlights</a> · <a href="#-what-it-does">Features</a> · <a href="#%EF%B8%8F-architecture">Architecture</a> · <a href="#-technology">Technology</a> · <a href="#-deployment-and-cicd">Deployment</a> · <a href="#-run-it">Run it</a></p>

## 🆕 New in 1.4: Outreach

Many employers take interns without advertising the place. **Outreach** helps you ask them: it builds a list of companies, finds the address each one publishes for applicants, and sends one e-mail per company from your own Gmail. Nothing is sent until you press send.

<table align="center">
<tr>
<td width="50%"><a href="docs/screenshots/web-outreach.png"><img src="docs/screenshots/web-outreach.png" alt="Outreach: choose companies with filters taken from your job preferences"></a><br><sub><b>Choose companies</b>: the filters start from your preferences</sub></td>
<td width="50%"><a href="docs/screenshots/web-outreach-list.png"><img src="docs/screenshots/web-outreach-list.png" alt="Outreach: one hiring address per company, with where it was found"></a><br><sub><b>Check the addresses</b>: one per company, with where it was found (made-up companies)</sub></td>
</tr>
</table>

**Three steps**

1. **Choose companies.** Country, city, field, keyword, tech companies, open internships and visa sponsors, filled from your job preferences. Or take only your Watchlist or your Pipeline.
2. **Check the addresses.** Each company gets one: a hiring inbox, else a named person, else the general inbox. Addresses are never guessed; every one shows where it was found.
3. **Write and send.** One text with the greeting, company name and open role filled in per company, a preview, your CV attached, and the choice to send or to save Gmail drafts.

For a single company you can also have your own AI model write a personal e-mail from your CV; the fact check flags anything your CV does not say.

**Where the addresses come from**, in this order: the company's job adverts, people from it who already e-mailed you, its website (contact, careers and about pages, obeying `robots.txt`, with a headless browser for pages built with JavaScript), and, only if you add a key, a web search. Many companies publish no address at all and want their application form.

**Integrations.** All optional, with your own keys, entered in **Settings → Integrations** and stored encrypted:

| Service | What it adds | Cost |
|---|---|---|
| **Gmail** (needed to send) | Sends or drafts your e-mails and notices replies, with the connection the Inbox already uses | free |
| [**Tavily**](https://tavily.com) | Searches the web for companies whose website shows no address | free monthly allowance |
| [**ZeroBounce**](https://www.zerobounce.net) | Checks that a mailbox exists before you write to it; dead ones are dropped | 100 free checks a month, then paid |
| [**Hunter.io**](https://hunter.io) | A second source of addresses | small free allowance |
| [**JobSpy**](https://github.com/speedyapply/JobSpy) | Addresses printed in Indeed adverts. Off unless the server sets `CAREERS_OUTREACH_ADVERTS=true`: Indeed's terms do not allow automated searching | free |
| **Your AI model** | Writes the single-company e-mails and follow-ups | your provider's |

**Careful by design:** one e-mail per company, 15 a day unless you change it (at most 100), a pause between sends, no second e-mail to an address within 30 days without asking, nothing goes out with a `[bracket]` left to fill in, and a follow-up is suggested after a week without a reply. You are responsible for what you send and for the rules on unsolicited e-mail where you and the company are.

## 🗺️ The diagrams

<table align="center">
<tr>
<td width="33%" align="center"><a href="docs/media/how-it-works.png"><img src="docs/media/how-it-works.png" alt="How AI Career Tracker works: life of a posting, matching to your spec and CV, CV Studio with fact guard, AI inbox"></a><br><b>How it works</b><br><sub>a posting from page to feed, CV tailoring, the inbox</sub></td>
<td width="33%" align="center"><a href="docs/media/system-design.png"><img src="docs/media/system-design.png" alt="AI Career Tracker system design: clients, Caddy, FastAPI, hybrid search, PostgreSQL, AI layer, task and notification queues, worker, outside world"></a><br><b>System design</b><br><sub>clients, API, search, database, AI, queue, workers</sub></td>
<td width="33%" align="center"><a href="docs/media/codebase.png"><img src="docs/media/codebase.png" alt="AI Career Tracker codebase structure: backend layers, modules by feature, tested rules, web app folders and scaling by adding workers"></a><br><b>Codebase structure</b><br><sub>layers, modules, tested rules, scaling</sub></td>
</tr>
</table>

<p align="center"><sub>Click a diagram to open it full size. A fourth one, <a href="docs/media/technical.png">under the hood</a>, covers search, the task queue, ingest, security and AI scoring.</sub></p>

## 🏆 What we achieved

<table align="center">
<tr>
<td align="center" width="25%"><b>6,583</b> employers<br><sub>watched on their own career pages</sub></td>
<td align="center" width="25%"><b>11,086</b> open roles<br><sub>one card each, no reposts</sub></td>
<td align="center" width="25%"><b>1,818</b> duplicates folded<br><sub>into 902 multi-link roles</sub></td>
<td align="center" width="25%"><b>59</b> countries<br><sub>Europe · Middle East · Africa</sub></td>
</tr>
<tr>
<td align="center"><b>11</b> job systems<br><sub>Greenhouse, Lever, Workday, Personio…</sub></td>
<td align="center"><b>11</b> fields<br><sub>tech, architecture, engineering, finance…</sub></td>
<td align="center"><b>13,089</b> visa sponsors<br><sub>matched to the NL IND register</sub></td>
<td align="center"><b>11</b> AI providers<br><sub>Ollama, Claude, OpenAI, Groq…</sub></td>
</tr>
</table>

<sub>Live numbers from the development database at the time of writing.</sub>

## 🖥️ The product in six screens

<table>
<tr>
<td width="33%"><img src="docs/screenshots/web-jobs.png" alt="Search"><br><b>🔎 Search</b><br><sub>Words and meaning combined, operators, filters for field, country, city, remote, level, salary, visa sponsor.</sub></td>
<td width="33%"><img src="docs/screenshots/web-job-one-role.png" alt="One role, one card"><br><b>🧩 One role, one card</b><br><sub>The same role in four cities or on three sites is one job with every link. The employer's link wins.</sub></td>
<td width="33%"><img src="docs/screenshots/web-my-feed.png" alt="My feed"><br><b>🎯 My feed</b><br><sub>Your field, countries, titles and CV skills rank every job. New countries are collected for you.</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/web-cv-studio.png" alt="CV Studio"><br><b>📄 CV Studio</b><br><sub>Import PDF, Word, LaTeX or Reactive Resume. Edit live, tailor per job with AI, export PDF.</sub></td>
<td><img src="docs/screenshots/web-pipeline.png" alt="Pipeline"><br><b>🧭 Pipeline</b><br><sub>Shortlisted → offer with timeline, to-dos and response stats. Drag, or let the inbox move it.</sub></td>
<td><img src="docs/screenshots/web-inbox.png" alt="Inbox"><br><b>📬 Inbox assistant</b><br><sub>Gmail: invites, tests, offers and rejections linked to the right job, always undoable, archived in Gmail on request.</sub></td>
</tr>
</table>

<details>
<summary><b>More screens</b>: setup dialog, visa sponsors, settings, crawler, job boards, light mode, phone</summary>
<br>
<table>
<tr><td width="50%"><img src="docs/screenshots/web-setup-field.png" alt="Setup: field"></td><td width="50%"><img src="docs/screenshots/web-setup-places.png" alt="Setup: places"></td></tr>
<tr><td><img src="docs/screenshots/web-sponsors.png" alt="Visa sponsors"></td><td><img src="docs/screenshots/web-settings.png" alt="Settings"></td></tr>
<tr><td><img src="docs/screenshots/web-crawler-jobs.png" alt="Crawler: stored jobs"></td><td><img src="docs/screenshots/web-job-boards.png" alt="Job boards"></td></tr>
<tr><td><img src="docs/screenshots/web-jobs-light.png" alt="Light mode"></td><td align="center"><img src="docs/screenshots/web-mobile.png" alt="Phone" width="45%"></td></tr>
</table>
</details>

## ✨ What it does

| | |
|---|---|
| **Your spec, once** | Field, countries or regions, cities, job titles, level, work mode, language, visa needs, plus your **CV**. Every job from then on is filtered and ranked for you (see [Architecture](#️-architecture)). |
| **Employer-direct first** | Career pages are crawled continuously. LinkedIn, Indeed, Glassdoor and Bayt are searched with *your* job titles in *your* countries (via [JobSpy](https://github.com/speedyapply/JobSpy), opt-in), and the Crawler page shows the exact keywords before it runs. Internships are searched in each country's own language (Praktikum, stage, tirocinio…). |
| **Your countries drive the crawler** | Pick the UAE or Germany in your profile and the crawler starts finding employers there; the job list tells you while it fills. |
| **CV-aware ranking** | Skills read from your CV join your profile skills in the match score; with an AI model the fit score explains itself and is capped by hard facts ("Dutch required, your CV lists no Dutch"). |
| **CV Studio** | Import PDF, Word, LaTeX or **Reactive Resume** JSON into sections you can edit one by one. Three LaTeX layouts compiled by **Tectonic** in a sandbox (no shell escape), rebuilt live; A4 or Letter. Connect your own Reactive Resume instance to import, push edits back and export its PDF. |
| **AI tailoring per job** | Rewrites your summary and bullets for one posting and writes the cover letter. A **fact guard** rejects any new number, employer or skill your CV does not already contain. Your CV is encrypted at rest and only sent to the AI provider you chose, after you agree. |
| **Inbox that moves your pipeline** | Interview invites, assessments, offers, rejections and recruiter messages are recognised in English, Dutch and German, linked to the right job, and can move your card automatically above a confidence you set (always undoable). Only extracted facts are stored, never the e-mail text, and the Gmail token is encrypted (see [Security and privacy](#security-and-privacy)). |
| **Outreach** | Ask companies for an internship or a job: one published address and one e-mail per company, from your own Gmail (see [New in 1.4](#-new-in-14-outreach)). |

## 🏗️ Architecture

Two processes share one PostgreSQL database. The **API** answers the web and mobile apps; one or more **workers** do the slow work (crawling, embeddings, alerts, e-mail). They talk only through the database, so there is no message broker to run.

```mermaid
flowchart LR
    subgraph Clients
        W["Web app<br/>React + TypeScript"]
        M["Mobile app<br/>Flutter"]
    end
    subgraph Server
        A["API<br/>FastAPI"]
        K["Worker(s)<br/>crawler · scheduler"]
    end
    DB[("PostgreSQL<br/>pgvector · full text · pg_trgm<br/>task queue")]
    LLM["Your AI model<br/>Ollama or an API key"]
    G["Gmail API<br/>read · archive · send"]
    S["Employers' career pages<br/>job systems · job boards (opt-in)"]

    W -- "/api/v1" --> A
    M -- "/api/v1" --> A
    A <--> DB
    K <--> DB
    K --> S
    A --> LLM
    K --> LLM
    A --> G
```

### Backend layers

A request travels downwards and nothing calls upwards.

```mermaid
flowchart TD
    R["api/v1 · routes<br/>HTTP only: parameters, sign-in, rate limit, cookies, downloads"]
    SC["schemas<br/>request bodies and documented responses"]
    U["usecases<br/>what one endpoint does: rules, order of steps, commit"]
    SV["services<br/>domain logic shared with the worker"]
    RP["repositories<br/>every database query, never commit"]
    MD["models<br/>SQLAlchemy tables"]
    R --> U
    R -.-> SC
    U --> SV
    U --> RP
    U -.-> SC
    SV --> RP
    SV --> MD
    RP --> MD
```

| Folder in `backend/app` | Holds | Must not |
|---|---|---|
| `api/v1/` | one router per domain | query the database, declare request models |
| `schemas/` | Pydantic request and response shapes | know about the web framework |
| `usecases/` | one module per router, one function per endpoint | import FastAPI, write queries |
| `services/` | search, ingest, scoring, mail, auth, scheduling, AI clients | import FastAPI, write queries |
| `repositories/` | every database query, one module per area | commit |
| `models/` | tables | hold business rules |
| `core/` | settings, database, security, errors, rate limit, logging | depend on a feature |
| `crawler/`, `cvtools/`, `workers/` | self-contained subsystems | be imported by routes without a use case or service between |

These rules are tests (`backend/tests/test_architecture.py`), so a shortcut fails the build. Every endpoint also documents what it answers, and the test suite checks each answer against that shape.

<details>
<summary><b>What happens in one request</b></summary>

```mermaid
sequenceDiagram
    participant C as Web / mobile
    participant T as Trace and guard
    participant R as Route
    participant U as Use case
    participant P as Repository / service
    participant D as PostgreSQL
    C->>T: PUT /api/v1/me/jobs/42 {stage: "applied"}
    T->>T: request id, rate limit
    T->>R: sign-in checked, body validated
    R->>U: set_stage(...)
    U->>P: read the job and the user's entry
    P->>D: query
    U->>P: record the stage change in the timeline
    U->>D: commit
    U-->>C: 200 JSON + X-Request-ID
```

- **Errors:** below the routes, refusing a request means `raise AppError(status, message)`; one handler turns it into `{"detail": message}`. Anything unexpected is logged with its traceback and answered with a plain 500 that carries the request id, never internal details.
- **Logs:** each line carries the request id; passwords, tokens and keys written into a message are replaced with `***`.
</details>

### Web app (`frontend/src`)

```
app/                     shell, navigation and routes; every page but the job list loads when first opened
features/<name>/api.ts   the feature's server calls, response types and query hooks
features/<name>/*.tsx    its screens and components
shared/api               the one HTTP client (access token in memory, silent refresh)
shared/ui, shared/lib    building blocks used by several features
```

Screens never call the server themselves (a test enforces it). Server state lives in TanStack Query; a page that fails shows a message while the rest of the app keeps working.

### The life of a job posting

```mermaid
flowchart LR
    D["Discover employers<br/>seed list · registers · your countries"] --> L["Locate the careers page<br/>or job system"]
    L --> F["Read it<br/>job-system API · JSON-LD · HTML · browser"]
    F --> N["Normalise<br/>place · field · language · level · salary"]
    N --> X["Fold duplicates<br/>one role, every link"]
    X --> E["Embed<br/>local model"]
    E --> Q["Searchable and ranked for you"]
    Q --> AL["Alerts · pipeline · expiry"]
```

| Part | How it works |
|---|---|
| **Task queue** | A `tasks` table. A worker takes the oldest task that may run while holding a database lock for claiming, so two workers never take the same one. Tasks that would get in each other's way wait. |
| **Several workers** | Each writes a heartbeat. One idle worker holds the *lead* and alone runs the scheduler, so scans, alerts and e-mails do not happen twice. |
| **Politeness** | robots.txt is honoured, requests to one host are spaced out, and a board that blocks a search is left to rest. |
| **Hybrid search** | Weighted full-text with synonyms and typo tolerance, plus pgvector similarity, merged with reciprocal rank fusion. |
| **AI fit score** | The model scores your CV against the posting with evidence; facts the server knows cap the score; results are cached by CV, posting and model. |

<details>
<summary><b>Data model</b></summary>

```mermaid
erDiagram
    COMPANIES ||--o{ JOBS : posts
    JOBS ||--o{ JOB_SKILLS : lists
    USERS ||--o{ USER_JOBS : tracks
    JOBS ||--o{ USER_JOBS : "appears in"
    USERS ||--o{ JOB_EVENTS : "timeline"
    USERS ||--o{ SAVED_SEARCHES : saves
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ USER_DOCS : "CVs and letters"
    USERS ||--o{ MAIL_ACCOUNTS : connects
    MAIL_ACCOUNTS ||--o{ MAIL_EVENTS : yields
    JOBS ||--o{ JOB_SCORES : "scored per user"
```

Schema changes are Alembic migrations in `backend/migrations/versions/`.
</details>

### Security and privacy

| Topic | Practice |
|---|---|
| **Passwords** | Argon2; the same work is done for an unknown e-mail, so timing does not reveal accounts |
| **Sessions** | Short-lived access token; rotating refresh token in an httpOnly cookie, stored as a hash. Re-using an old one signs the whole device out |
| **Secrets at rest** | AI keys, lookup-service keys, the Gmail token and your CV for AI scoring are encrypted |
| **Mail** | Gmail access (read, archive what you choose, send the Outreach e-mails you press send on; never delete); from your inbox, extracted facts are stored, not the e-mail text |
| **Outbound requests** | Addresses a user types are checked so the server cannot be pointed at private hosts (set this on public servers) |
| **Abuse** | Rate limits per address, stricter ones on sign-in and CV tools; security headers on every response |
| **Your data** | Export everything or delete the account from Settings |

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). API reference: `/api/docs` on a running server.

<details>
<summary><b>Under the hood diagram</b></summary>
<br>

<p align="center"><img src="docs/media/technical.png" width="100%" alt="Under the hood: hybrid search, task queue, ingest pipeline, auth and secrets, AI fit score, indexes and API surface"></p>

<sub>Vector versions: <a href="docs/media/system-design.svg">system-design.svg</a> · <a href="docs/media/how-it-works.svg">how-it-works.svg</a> · <a href="docs/media/codebase.svg">codebase.svg</a> · <a href="docs/media/technical.svg">technical.svg</a> · regenerate with <code>python3 docs/media/system_design.py</code>, <code>how_it_works.py</code>, <code>codebase.py</code> and <code>technical.py</code></sub>
</details>

<table>
<tr>
<td width="55%"><img src="docs/screenshots/web-crawler.png" alt="The crawler explained in the app"></td>
<td><b>The same pipeline, inside the app.</b><br><br>The Crawler page shows each step with what it does, when it runs and live numbers. It is <b>Running</b>, <b>Paused</b> by its schedule, or <b>Stopped</b>, with a heartbeat, and every task can be paused, resumed or stopped between steps.</td>
</tr>
</table>

## 🗂️ Project layout

```
backend/        FastAPI app, worker, crawler, migrations, tests, starter data
frontend/       React web app, unit and end-to-end tests
deploy/         Caddy, Oracle Cloud and backup scripts
docs/           architecture, deployment guides, screenshots and diagrams
setup.sh        one command to install and run
Makefile        everyday commands (make help)
```

## 🧰 Technology

| Layer | Technologies |
|---|---|
| **API** | Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · Uvicorn · PyJWT · Argon2 · cryptography (Fernet) |
| **Data & search** | PostgreSQL 16 · pgvector (HNSW) · weighted full-text `tsvector` · `pg_trgm` typo tolerance · reciprocal rank fusion · fastembed (ONNX) embeddings |
| **Crawling** | httpx · BeautifulSoup + lxml · Playwright (Chromium) · 11 ATS adapters (Greenhouse, Lever, Workday, Personio, Ashby, Recruitee, SmartRecruiters, Teamtailor, BambooHR, Workable, Homerun) · JSON-LD · robots.txt |
| **Job boards** | JobSpy: LinkedIn · Indeed · Glassdoor · Bayt, with per-board health and back-off |
| **CV** | pypdf · pdfminer.six · LaTeX templates compiled by Tectonic · Reactive Resume REST API and JSON |
| **AI** | Provider-agnostic LLM client: Ollama · Claude · OpenAI · Groq · OpenRouter · DeepSeek · Qwen · Kimi · GLM · Grok · any OpenAI-compatible endpoint; JSON mode with fallbacks; fact guard |
| **Mail & auth** | Gmail API (OAuth, read, archive, send) · Firebase Auth · Google Sign-In · SMTP alerts |
| **Web** | React 18 · TypeScript (strict) · Vite · TanStack Query & Virtual · React Router · Radix UI · cmdk · Recharts · Sonner |
| **Mobile** | Flutter ([separate repository](https://github.com/emelian-chkaira/ai-career-tracker-mobile)) |
| **Quality** | Ruff · ESLint · Prettier · pytest on real Postgres (355) · Vitest + Testing Library (43) · architecture tests · Playwright end-to-end (8) · scripted screenshots and video |
| **Ops** | Docker Compose · Caddy (HTTPS) · Render · Neon Postgres · Oracle Cloud free tier · GitHub Actions CI |

## 🌍 Deployment and CI/CD

**Live demo:** [ai-career-tracker-gmwn.onrender.com](https://ai-career-tracker-gmwn.onrender.com)

| Piece | How it runs |
|---|---|
| **Hosting** | [Render](https://render.com) web service built from the `Dockerfile` (API and web app in one container), Frankfurt, defined in [`render.yaml`](render.yaml) |
| **Database** | [Neon](https://neon.com) serverless Postgres with pgvector, Frankfurt, over a direct (unpooled) connection |
| **Continuous integration** | GitHub Actions: lint and layout checks; backend tests against a real Postgres with pgvector; frontend unit tests and production build |
| **Continuous deployment** | A push to the `demo` branch is built and deployed by Render; Alembic migrations run when the API starts |
| **Demo mode** | One-click guest accounts, a feature tour, and a Crawler page with made-up data. No crawler worker runs online |

Releasing: merge `main` into `demo` and push. Full guide: [docs/DEPLOY_RENDER.md](docs/DEPLOY_RENDER.md).

## 🚀 Run it

You need **[Docker](https://docs.docker.com/get-docker/)**, installed and running. Python 3.11+ and Node 18+ are optional: without them everything runs in Docker.

```bash
git clone https://github.com/emelian-chkaira/ai-career-tracker.git && cd ai-career-tracker
./setup.sh          # installs, creates the database, loads starter data, starts everything
```

On Windows, run it inside WSL. The first run downloads a lot and takes several minutes.

**Then open http://localhost:8787.** On a fresh install a welcome guide opens by itself:

1. **Create your account.** The first one is the administrator.
2. **Answer the short setup:** field, countries or remote, job titles, skills.
3. **Browse.** The starter data (6,583 companies, 11,000+ listings, the NL IND sponsor register) is there from the first minute. It is a snapshot; the worker brings it up to date.

| To | Do this |
|---|---|
| Stop | `Ctrl+C` (Docker mode: `docker compose down`) |
| Start again | `./setup.sh` (safe to repeat, nothing is overwritten) |
| See what the crawler is doing | The **Crawler** page, or `backend/data/worker.log` (Docker mode: `docker compose logs -f worker`) |

### Optional features

Each one is off until you set it up. Settings go in the `.env` file that `setup.sh` creates; restart afterwards.

| Feature | What to do |
|---|---|
| **AI scoring, CV tailoring, inbox reading** | In the app: **Settings → AI model & CV**. Choose local [Ollama](https://ollama.com) or paste your own API key. Nothing in `.env`. |
| **Sign in with Google** | Create a free Google OAuth *Web application* client, add `http://localhost:8787` as an authorized JavaScript origin, set `CAREERS_GOOGLE_CLIENT_ID`. |
| **Connect Gmail** | The same client plus `CAREERS_GOOGLE_CLIENT_SECRET`, the Gmail API and a redirect address: [step by step](docs/GMAIL_OAUTH.md). |
| **E-mail alerts and password reset** | Set `CAREERS_SMTP_*` (examples in [.env.example](.env.example)). |
| **Job boards** (LinkedIn, Indeed, Glassdoor, Bayt) | See *Optional job boards* below. |
| **Identify your crawler** | Set `CAREERS_CONTACT` to your website or e-mail so site owners can reach you. |

<details>
<summary><b>Manual setup</b></summary>

```bash
docker compose up -d db                        # Postgres + pgvector on :5433
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/playwright install chromium
cp ../.env.example ../.env                     # set CAREERS_JWT_SECRET
./run.sh api                                   # http://localhost:8787 · API docs at /api/docs
./run.sh worker                                # second terminal: crawling, alerts, embeddings (run it again for more workers)
cd ../frontend && npm install && npm run dev   # http://localhost:5173
```
</details>

<details>
<summary><b>Configuration</b></summary>

| Variable | Purpose |
|---|---|
| `CAREERS_CRAWL_COUNTRIES` | Countries or regions to collect, e.g. `NL,BE,DE` or `benelux,gcc` (also on the Crawler page) |
| `CAREERS_KEEP_REMOTE` | Also keep remote jobs open to those countries |
| `CAREERS_KEEP_DOMAINS`, `CAREERS_MAX_JOB_AGE_DAYS`, `CAREERS_DELETE_EXPIRED_AFTER_DAYS` | What is stored and for how long (the age limit never removes a job the employer's own site still lists) |
| `CAREERS_FIREBASE_API_KEY`, `CAREERS_GOOGLE_CLIENT_ID` | Firebase and Google sign-in (without them: built-in e-mail sign-in) |
| `CAREERS_SMTP_*`, `CAREERS_MAIL_FROM` | Alert and account e-mails |
| `CAREERS_OPEN_CRAWLER`, `CAREERS_ALLOW_PRIVATE_HOSTS` | Set both to `false` on a public server |
| `CAREERS_BOARD_SITES` | Optional job boards, see below |

The crawl schedule (days, hours, revisit interval, parallel sites) is set on the Crawler page. Everything else: [.env.example](.env.example).
</details>

<details>
<summary><b>AI models</b></summary>

**Ollama** on your own computer, or your own key for **Claude**, **OpenAI**, **Groq**, **OpenRouter**, **Grok**, **DeepSeek**, **Qwen**, **Kimi**, **GLM**, or any OpenAI-compatible endpoint. Choose a model per task (scoring, tailoring, inbox, assistant). Keys are encrypted and never sent back to the browser.
</details>

<details>
<summary><b>Optional job boards: LinkedIn, Indeed, Glassdoor, Bayt</b></summary>

Off by default. Uses the open-source [JobSpy](https://github.com/speedyapply/JobSpy) library (MIT). These boards' terms do not allow automated searching, so it is meant for personal use and never fights a block: one board at a time, spaced requests, and a board that blocks it rests (10 minutes for LinkedIn, doubling each time).

```bash
cd backend && .venv/bin/pip install -r requirements-boards.txt
echo "CAREERS_BOARD_SITES=linkedin,indeed,glassdoor,bayt" >> .env.local
```

Outreach can also collect the addresses printed in Indeed adverts; that is a separate switch, `CAREERS_OUTREACH_ADVERTS=true`.

Crawler → **Job boards** shows each board's health and exactly which keywords and countries the next search uses.

Automatic runs search for internships in each country's own language (Praktikum, Werkstudent, stage, tirocinio, alternance…) alongside people's job titles. There are usually more searches than one run allows (`CAREERS_BOARD_MAX_SEARCHES`), so every run reaches all countries and the next one carries on where it stopped.
</details>

<details>
<summary><b>Tests, media and deployment</b></summary>

```bash
cd backend && .venv/bin/python -m pytest tests -q   # 355 tests on a real Postgres
cd frontend && npx vitest run && npx playwright test # 42 unit tests, then 8 end-to-end (app must be running)
make lint                                             # Ruff, ESLint, Prettier, as CI runs them (Node 20.19+)
cd frontend && npm run media                         # re-make screenshots and the demo video
```

Deploy for free with [Oracle Cloud](docs/DEPLOY_ORACLE.md) or [Render](docs/DEPLOY_RENDER.md); sign-in via [Firebase](docs/FIREBASE.md); inbox via [Gmail OAuth](docs/GMAIL_OAUTH.md). Read [DATA_SOURCES.md](DATA_SOURCES.md) first and set `CAREERS_CONTACT`.
</details>

---

<p align="center"><sub>👤 Built by Emelian Chkaira: <a href="https://emelianchkaira.netlify.app">portfolio website</a></sub></p>

<p align="center"><sub>📱 Native app: <a href="https://github.com/emelian-chkaira/ai-career-tracker-mobile">ai-career-tracker-mobile</a> · 📐 <a href="PLAN.md">Design notes</a> · 🤝 <a href="CONTRIBUTING.md">Contributing</a> · MIT licensed</sub></p>
