# Changelog

All notable changes to AI Career Tracker. Versions follow [Semantic Versioning](https://semver.org): MAJOR.MINOR.PATCH.
The current version is also shown in the app (sidebar, "What's new") and by `GET /api/v1/version`.

To release: add an entry here, then set the same number in `backend/app/version.py` and `frontend/package.json` (a test checks all three agree).

## [1.4.0] - 2026-12-07

### Added
- **Outreach**, a new page to ask companies for an internship or a job: filter companies from your job preferences, your Watchlist or your Pipeline, find the address each one publishes, and send one e-mail per company from your own Gmail or save drafts.
- Addresses are read from job adverts, your inbox and company websites (with a headless browser for pages built with JavaScript). Nothing is guessed.
- Optional lookup services with your own keys, entered in Settings → Integrations: Tavily (web search), ZeroBounce (does the mailbox exist) and Hunter.io. Indeed adverts through JobSpy, if the server allows it.
- A daily sending limit, one e-mail per company, follow-ups after a week, reply tracking, and AI-written e-mails for a single company with a fact check.
- "Write to them" on a job opens that company in Outreach.
- Job e-mails can be archived in Gmail, by hand or after a sync.
- Pipeline cards expand and collapse.
- Outreach can search all matching companies in one run (up to 2,000 on the list), and finish a search that was stopped.
- "Archive everything handled" in the Inbox archives, in Gmail, every job e-mail you have already dealt with.

### Changed
- Gmail is now also used to send the Outreach e-mails you press send on.
- Internships are searched in each country's own language, taking turns between countries.
- Developer and internship titles are recognised in German, Dutch, French, Italian and Spanish.

### Fixed
- Rejection e-mails reach the Pipeline even for unknown employers or e-mails that name no role.
- Jobs an employer still lists are no longer removed.
- The Outreach country filter lists only companies based in the chosen countries, not companies elsewhere that have a job there.
- An `e-mail us` link on a website no longer makes the Outreach lookup of that company fail.
- An employer with no website is tried once, so the crawler can find its website and career page.

## [1.3.0] - 2026-11-29

### Added
- Pipeline cards show the latest e-mail linked to the job. "Read e-mail" opens the text, read live from Gmail and not stored.
- A company filter and a search box on the Pipeline.
- Gmail can be read for the last 24 hours, 3 days or week.

### Changed
- Redesigned Pipeline: wider columns, empty stages folded into thin strips, clearer cards.
- Jobs you have applied for leave the Jobs and Internships lists; they stay in the Pipeline.
- Filters, scroll position and the open job are remembered while the browser tab is open.

## [1.2.0] - 2026-11-28

### Added
- A Country filter directly on the Jobs and Internships filter bar, with a search box. In My feed it replaces your preferred places until you clear it.

## [1.1.0] - 2026-11-26

### Added
- A welcome guide that opens by itself on a fresh installation.
- Several crawler workers can run side by side, with a worker list and the reason a task is waiting.
- Posting dates are read from the employer's own page.

### Changed
- Jobs show the employer's posting date or "Unknown date". The date filter leaves unknown dates out and date ordering puts them last.
- New sign-in page: worldwide search, a dark job preview and a gently moving background.
- Clearer setup instructions; stopping the app now stops the crawler too.

### Fixed
- Google sign-in now removes the password and sessions of an account whose e-mail address was never confirmed.

## [1.0.2] - 2026-11-24

### Added
- CV Studio library: keep several CVs and several cover letters per account, with folders, rename, duplicate, delete and one default scoring CV.
- Upload several CVs at once; each CV and each letter has its own PDF.
- Score a job with a CV you choose (job panel and "AI score best 60"); the score shows which CV it used.
- AI assistant in CV Studio: give it a prompt and it edits the selected CV or cover letter, shows every change, and saves in place or as a copy in a folder. Opening CV Studio from a job suggests changes for that posting.
- AI cover letters are written from your prompt, your CV and your own saved letters, in your voice.
- "My CV" layout that matches the author's own CV, and cover letters as PDF in the same look.
- Version number and this changelog inside the app.

### Changed
- One button system across the app: same height, padding and corner radius everywhere.
- CV Studio side bar has more room.
- Jobs page redesign: search modes, cleaner list, AI-score-only matches, NL IND labels.

### Fixed
- PDF import: skill groups with bold labels are read correctly and duplicate header links are folded.

## [1.0.1] - 2026-11-22

### Added
- Crawler page with live status, pause and resume, six tabs and grouped tasks.
- Job boards (LinkedIn, Indeed, Glassdoor, Google Jobs) through JobSpy; one role, one job.
- Crawl memory per employer, dead-link removal and a recency window.
- CV Studio workspace, AI fit scoring, per-job CV tailoring, application tracking and the assistant.
- Per-user feed with sectors, countries and regions; one-click setup dialog; command bar and shortcuts.

### Changed
- Renamed to AI Career Tracker with a standard dark theme and shared components.
- README rebuilt with architecture and technical infographics.

## [1.0.0] - 2026-11-18

### Added
- First release: employer career-page crawler, hybrid search (PostgreSQL full text plus pgvector), accounts with Firebase sign-in, Gmail inbox classification, production deployment (Docker, Render, Oracle) and Firebase guide.
