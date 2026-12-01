"""The shapes of the crawler operator's answers (/admin). See `responses.py` for how they are attached and checked."""

import datetime as dt

from pydantic import Field

from app.schemas.responses import Out, Page


class Created(Out):
    id: int
    name: str


class Removed(Out):
    removed: int


class ScanOutcome(Out):
    note: str | None
    n: int


class AdminStats(Out):
    users: int
    companies: int
    companies_scanned: int
    companies_with_jobs: int
    open_jobs: int
    embedded_jobs: int
    sponsors: int
    saved_searches: int
    emails_pending: int
    scan_outcomes: list[ScanOutcome]


# ------------------------------------------------------------------ the crawl as steps
class LastTask(Out):
    kind: str
    status: str
    at: dt.datetime | None


class SourceCount(Out):
    source: str | None
    n: int


class KeyCount(Out):
    key: str | None
    n: int


class DiscoverStep(Out):
    companies: int
    by_source: list[SourceCount]
    last: LastTask | None


class LocateStep(Out):
    with_careers_page: int
    with_job_system: int
    not_found: int
    never_visited: int


class ReadStep(Out):
    visited_hour: int
    visited_day: int
    due: int
    revisit_hours: int
    parallel: int


class UnderstandStep(Out):
    open_jobs: int
    embedded: int
    by_sector: list[KeyCount]
    by_mode: list[KeyCount]


class KeepStep(Out):
    countries: list[str]
    keep_remote: bool
    max_job_age_days: int
    delete_expired_after_days: int
    new_day: int
    expired_day: int


class NotifyStep(Out):
    saved_searches: int
    alerts_day: int
    emails_pending: int


class BoardsStep(Out):
    enabled: bool
    jobs: int
    last: LastTask | None
    every_hours: int


class CrawlSteps(Out):
    discover: DiscoverStep
    locate: LocateStep
    read: ReadStep
    understand: UnderstandStep
    keep: KeepStep
    notify: NotifyStep
    boards: BoardsStep


# ------------------------------------------------------------------ workers and settings
class WorkerSeen(Out):
    id: str
    pid: int | None
    host: str | None
    state: str
    task: str | None
    task_id: int | None
    inflight: int
    lead: bool
    old: bool
    seen_seconds: int


class WorkersStatus(Out):
    allowed: bool
    why: str
    next_start: str | None
    state: str
    seen_seconds: int | None
    inflight: int
    workers: list[WorkerSeen]
    note: str
    pid: int | None = None  # absent until a worker has reported once
    host: str | None = None
    task: str | None = None


class CrawlSchedule(Out):
    enabled: bool
    days: list[int]
    start: str
    end: str
    tz: str
    parallel: int
    revisit_hours: int


class ScheduleNow(CrawlSchedule):
    allowed_now: bool
    why: str
    next_start: str | None


class PerMinute(Out):
    t: dt.datetime
    n: int


class RecentScan(Out):
    name: str
    ats: str | None
    note: str | None
    at: dt.datetime


class RunningTask(Out):
    id: int
    kind: str
    started_at: dt.datetime | None
    progress: dict | None


class WorkerView(Out):
    running: bool
    idle_seconds: int | None
    status: WorkersStatus
    tasks: list[RunningTask]
    schedule: CrawlSchedule
    total: int
    due: int
    per_min: list[PerMinute]
    recent: list[RecentScan]
    rate_per_min: float
    eta_minutes: int | None
    open_jobs: int
    new_jobs_hour: int
    saved_careers_pages: int


class Speed(Out):
    browser_slots: int
    scan_threads: int
    page_wait_ms: int
    ats_first: bool
    internship_pass: bool


class PerfOut(Speed):
    parallel: int
    defaults: Speed
    limits: dict[str, tuple[int, int]]


class PolicyDefaults(Out):
    countries: list[str]
    keep_remote: bool
    keep_domains: list[str]
    keep_sectors: list[str]
    fields_mode: str
    max_job_age_days: int
    delete_expired_after_days: int


class PlaceCountry(Out):
    code: str
    name: str
    regions: list[str]


class PlaceRegion(Out):
    key: str
    label: str
    countries: list[str]


class Places(Out):
    countries: list[PlaceCountry]
    regions: list[PlaceRegion]


class Derived(Out):
    domains: list[str]
    sectors: list[str]
    users: int


class PolicyOut(PolicyDefaults):
    saved_domains: list[str]
    saved_sectors: list[str]
    defaults: PolicyDefaults
    places: Places
    derived: Derived
    by_sector: dict[str, int]
    by_country: dict[str, int]
    by_age: dict[str, int]
    by_domain: dict[str, int]


# ------------------------------------------------------------------ job boards
class Board(Out):
    site: str
    label: str
    note: str
    enabled: bool
    resting_until: str | None
    # the board's history, present once it has been searched
    last_run: str | None = None
    runs: int | None = None
    last_ok: str | None = None
    found_last: int | None = None
    found_total: int | None = None
    last_error: str | None = None
    error_at: str | None = None
    kind: str | None = None
    errors: int | None = None
    blocks_in_row: int | None = None
    rest_until: str | None = None


class Term(Out):
    term: str
    origin: str = Field(alias="from")  # where the term came from


class BoardSearch(Out):
    term: str
    country: str
    boards: list[dict]


class BoardPlan(Out):
    sites: list[str]
    terms: list[Term]
    countries: list[str]
    searches: list[BoardSearch]
    dropped: int
    total: int
    cursor: int | None
    cap: int
    results_per_board: int
    requests: int


class BoardsOverview(Out):
    enabled: bool
    installed: bool
    every_hours: int
    health: list[Board]
    plan: BoardPlan


# ------------------------------------------------------------------ companies and jobs
class AtsHealth(Out):
    ats: str
    companies: int
    failing: int
    open_jobs: int


class FailingCompany(Out):
    id: int
    name: str
    ats: str | None
    fail_count: int
    last_scan: dt.datetime | None
    scan_note: str | None


class HealthTotals(Out):
    companies: int
    never_scanned: int
    failing: int
    stale: int


class SourceHealth(Out):
    totals: HealthTotals
    by_ats: list[AtsHealth]
    failing: list[FailingCompany]


class Choice(Out):
    value: str
    n: int


class FilterOptions(Out):
    companies: dict[str, list[Choice]]
    jobs: dict[str, list[Choice]]


class AdminCompany(Out):
    id: int
    name: str
    website: str | None
    careers_url: str | None
    ats: str | None
    city: str | None
    country: str
    source: str | None
    last_scan: dt.datetime | None
    next_scan: dt.datetime | None
    scan_note: str | None
    fail_count: int
    notes: str | None
    open_jobs: int


class AdminCompanyPage(Page):
    items: list[AdminCompany]


class AdminJob(Out):
    id: int
    title: str
    url: str
    location: str | None
    city: str | None
    country: str
    countries: list[str]
    work_mode: str
    sector: str
    source: str | None
    status: str
    domain: str | None
    job_type: str
    posted_at: dt.date | None
    first_seen: dt.datetime
    last_seen: dt.datetime
    company_id: int
    company: str
    saved_by: int


class AdminJobPage(Page):
    items: list[AdminJob]


class BulkAdded(Out):
    added: int
    already_known: int
    ignored: list[str]
    scan_task_id: int | None
