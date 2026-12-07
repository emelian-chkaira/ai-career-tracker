"""The shapes of the main responses.

They describe the endpoints in the OpenAPI document (/api/docs). They are attached with `responses=`, so they do not re-write
what is sent; `tests/test_response_contracts.py` checks real answers against them, so they cannot drift."""

import datetime as dt

from pydantic import BaseModel, ConfigDict

from app.schemas.jobs import JobOut


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page(Out):
    total: int
    page: int
    limit: int


class CompanyOut(Out):
    id: int
    name: str
    website: str | None
    careers_url: str | None
    logo: str | None
    city: str | None
    description: str | None
    sponsor_status: str
    sponsor_match: str | None
    ats: str | None
    last_scan: dt.datetime | None
    open_jobs: int


class CompanyPage(Page):
    items: list[CompanyOut]


class LinkedEmail(Out):
    id: int
    subject: str | None
    sender: str | None
    received_at: dt.datetime | None
    category: str
    summary: str | None
    status: str
    link: str | None


class PipelineJob(JobOut):
    model_config = ConfigDict(extra="forbid")
    notes: str | None = None
    applied_at: dt.datetime | dt.date | None = None
    follow_up_at: dt.datetime | dt.date | None = None
    follow_up_note: str | None = None
    contact: str | None = None
    offer_details: str | None = None
    updated_at: dt.datetime
    emails: list[LinkedEmail]


class PipelineOut(Out):
    stages: list[str]
    items: list[PipelineJob]


class SavedSearchOut(Out):
    id: int
    name: str
    params: dict
    alert_frequency: str
    channel_email: bool
    last_run_at: dt.datetime | None
    created_at: dt.datetime


class NotificationOut(Out):
    id: int
    kind: str
    title: str
    body: str | None
    data: dict
    read: bool
    created_at: dt.datetime


class NotificationsOut(Out):
    unread: int
    items: list[NotificationOut]


class FollowedCompany(Out):
    company_id: int
    name: str
    search_id: int
    alert_frequency: str


class JobTaskOut(Out):
    id: int
    job_id: int
    title: str
    due_at: dt.datetime | dt.date | None
    done: bool
    done_at: dt.datetime | None


class DeviceSession(Out):
    id: str
    started: dt.datetime
    last_active: dt.datetime
    expires_at: dt.datetime


class MailAccountOut(Out):
    id: int
    provider: str
    label: str
    host: str
    port: int
    username: str
    folder: str
    days_back: int
    last_sync_at: dt.datetime | None
    last_error: str | None


class CrawlTaskOut(Out):
    id: int
    kind: str
    status: str
    progress: dict | None
    error: str | None
    created_at: dt.datetime
    finished_at: dt.datetime | None
    waiting: dict | None


class AdminUserOut(Out):
    id: str
    email: str
    role: str
    active: bool
    created_at: dt.datetime


class Release(Out):
    version: str
    date: str
    sections: dict[str, list[str]]


class VersionOut(Out):
    version: str
    released: str
    changelog: list[Release]


# ------------------------------------------------------------------ small answers used by many routes
class Ok(Out):
    ok: bool


class Changed(Out):
    changed: int


class TaskRef(Out):
    task_id: int


class TaskState(Out):
    id: int
    status: str


class QueuedTask(Out):
    task_id: int
    status: str


class OkStatus(Out):
    ok: bool
    status: str


class OkStage(Out):
    ok: bool
    stage: str | None


class Saved(Out):
    ok: bool
    updated_at: dt.datetime


class PdfOut(Out):
    pdf_b64: str
    engine: str
    bytes: int


class TextOut(Out):
    text: str


class UrlOut(Out):
    url: str


class JobRef(Out):
    title: str
    company: str


class Progress(Out):
    """A background job of yours (fit scoring, mail sync) and how far it is."""

    id: int
    status: str
    progress: dict | None
    error: str | None


# ------------------------------------------------------------------ accounts, jobs, market
class SentOut(Out):
    sent: bool


class AuthConfig(Out):
    google_client_id: str | None
    provider: str
    first_run: bool


class SectorCount(Out):
    key: str
    label: str
    blurb: str
    skills: list[str]
    titles: list[str]
    jobs: int


class CountryCount(Out):
    code: str
    name: str
    regions: list[str]
    jobs: int


class RegionCount(Out):
    key: str
    label: str
    countries: list[str]
    jobs: int


class ModeCount(Out):
    key: str
    label: str
    jobs: int


class SectorsOut(Out):
    sectors: list[SectorCount]
    countries: list[CountryCount]
    regions: list[RegionCount]
    work_modes: list[ModeCount]


class CountryCoverage(Out):
    code: str
    name: str
    collected: bool
    jobs: int
    employers: int
    to_read: int
    finding: str | None
    phase: str


class WorkerBrief(Out):
    state: str
    next_start: str | None
    why: str


class CoverageOut(Out):
    countries: list[CountryCoverage]
    worker: WorkerBrief
    active: bool


class CollectOut(Out):
    added: list[str]
    discovering: list[str]
    requested: list[str]


class SuggestOut(Out):
    skills: list[str]
    companies: list[str]
    titles: list[str]
    concepts: list[str]


class Kpi(Out):
    open_jobs: int
    new_7d: int
    prev_7d: int
    internships: int
    english_ok: int
    remote_jobs: int
    sponsor_jobs: int
    with_salary: int
    hiring_companies: int


class DayJobs(Out):
    day: dt.date
    new_jobs: int


class NameCount(Out):
    name: str | None
    jobs: int


class SkillTrend(Out):
    name: str
    jobs: int
    last_30d: int
    prev_30d: int
    trend: float | None


class HiringCompany(Out):
    id: int
    name: str
    logo: str | None
    sponsor_status: str
    jobs: int


class SalaryByType(Out):
    name: str
    n: int
    avg: float | None
    median: float | None


class AnalyticsOut(Out):
    kpi: Kpi
    daily: list[DayJobs]
    cities: list[NameCount]
    types: list[NameCount]
    languages: list[NameCount]
    companies: list[HiringCompany]
    skills: list[SkillTrend]
    salary: list[SalaryByType]


class Health(Out):
    ok: bool


class PublicTask(Out):
    id: int
    status: str
    progress: dict | None


# ------------------------------------------------------------------ pipeline and tracking
class TrackView(Out):
    stage: str | None
    notes: str | None
    applied_at: dt.datetime | None
    follow_up_at: dt.datetime | None
    follow_up_note: str | None
    contact: str | None
    offer_details: str | None


class StageOut(TrackView):
    job_id: int


class TrackEvent(Out):
    id: int
    kind: str
    title: str
    body: str | None
    at: dt.datetime
    meta: dict | None


class TrackOut(Out):
    track: TrackView | None
    events: list[TrackEvent]


class DayCount(Out):
    day: dt.date
    count: int


class StatsOut(Out):
    applications_per_day: list[DayCount]
    total: int
    by_stage: dict[str, int]
    funnel: dict[str, int]
    active: int
    response_rate: float | None
    avg_days_to_response: float | None
    follow_ups_due: int


class FollowUp(Out):
    job_id: int
    title: str
    company: str
    stage: str
    at: dt.datetime
    note: str | None
    overdue: bool


class OpenTaskOut(JobTaskOut):
    job_title: str
    company: str


class SearchRef(Out):
    search_id: int


class ExportedAccount(Out):
    email: str
    name: str
    created_at: dt.datetime
    profile: dict | None


class AccountExport(Out):
    """Everything stored about you; each list holds the rows of one table."""

    exported_at: dt.datetime
    account: ExportedAccount
    cv: dict | None
    cv_draft: dict | None
    ai_settings: dict | None
    pipeline: list[dict]
    timeline: list[dict]
    tasks: list[dict]
    saved_searches: list[dict]
    ai_scores: list[dict]
    assistant_messages: list[dict]
    mail_events: list[dict]
    mail_accounts: list[dict]
    notifications: list[dict]
    outreach: dict


# ------------------------------------------------------------------ CV tools (a CV is the user's own free-form document: `dict`)
class ImportedCv(Out):
    cv: dict
    latex: str | None
    text: str
    source: str


class ParsedCv(Out):
    cv: dict
    latex: str
    source: str


class Edit(Out):
    section: str
    title: str
    before: str
    after: str


class Rejected(Out):
    section: str
    title: str
    why: str


class AiTailored(Out):
    cv: dict
    changes: list[Edit]
    rejected: list[Rejected]
    gaps: list[str]
    notes: str
    fit: str
    latex: str
    job: JobRef


class GapProposal(Out):
    id: str
    kind: str
    section: str
    term: str
    text: str
    why: str
    index: int | None = None
    role: str | None = None


class GapTip(Out):
    id: str
    kind: str
    text: str


class GapsOut(Out):
    target: str
    label: str
    covered: list[str]
    proposals: list[GapProposal]
    tips: list[GapTip]


class Compilers(Out):
    local: bool
    local_name: str
    public: list[str]
    ai: bool


class LatexOut(Out):
    latex: str


class TemplateChoice(Out):
    id: str
    label: str


class Templates(Out):
    templates: list[TemplateChoice]
    papers: list[str]


class PreviewPdf(PdfOut):
    cached: bool


class TailorPreview(Out):
    cv: dict
    keywords: list[str]
    matched: list[str]
    gaps: list[str]
    match_score: int
    target: JobRef
    text: str
    html: str
    ai: bool
    latex: str | None = None  # only when you sent your own LaTeX
    changes: list | None = None
    pdf_b64: str | None = None  # only with compile=true
    pdf_error: str | None = None


class LetterJob(JobRef):
    url: str


class CoverDraft(Out):
    text: str
    matched: list[str]
    gaps: list[str]
    placeholders: int
    ai: bool
    job: LetterJob


class TailoredCv(Out):
    cv: dict
    latex: str
    template: str
    report: dict | None
    cover_letter: str | None
    model: str | None
    updated_at: dt.datetime


class AutoTailor(Out):
    on: bool
    stages: list[str]
    push_rr: bool
    consent: bool
    available_stages: list[str]


class StoredCv(Out):
    cv: dict
    updated_at: dt.datetime


class StoredDraft(Out):
    draft: dict
    updated_at: dt.datetime


class DocMeta(Out):
    id: int
    kind: str
    name: str
    is_default: bool
    folder: str
    job_id: int | None
    note: str
    updated_at: dt.datetime


class DocFull(DocMeta):
    data: dict


class Library(Out):
    docs: list[DocMeta]
    folders: list[str]


# ------------------------------------------------------------------ AI: scores, chats, coach
class FitScore(Out):
    score: int
    verdict: str
    reason: str
    strengths: list[str]
    gaps: list[str]
    flags: list[str]
    summary: str | None
    cv_name: str | None
    model: str
    at: dt.datetime


class ChatMessage(Out):
    id: int
    role: str
    content: str
    model: str | None
    at: dt.datetime


class ChatLog(Out):
    messages: list[ChatMessage]


class Exchange(Out):
    user: ChatMessage
    assistant: ChatMessage


class CoachReply(Out):
    reply: str
    proposals: list[dict]
    missing: list[str]


class MissingTerms(Out):
    missing: list[str]


class CoachApplied(Out):
    ok: bool
    skills: int
    projects: int


class CvChatReply(Out):
    """Chat about a CV returns `cv` and `changes`; chat about a cover letter returns `letter`."""

    reply: str
    cv: dict | None = None
    changes: list[Edit] | None = None
    letter: str | None = None


class SuggestedJob(JobRef):
    id: int


class Suggestion(Out):
    id: str
    label: str
    prompt: str
    target: str
    needs_detail: bool | None = None


class Suggestions(Out):
    job: SuggestedJob
    suggestions: list[Suggestion]


class AiProvider(Out):
    id: str
    label: str
    kind: str
    models: list[str]
    needs_key: bool
    base_url: str | None
    note: str
    tier: str


class AiSettings(Out):
    provider: str | None
    model: str | None
    base_url: str | None
    has_key: bool
    task_models: dict[str, str]
    style: dict
    tasks: list[str]
    tones: list[str]
    resolved: dict[str, str | None]


class AiTest(Out):
    ok: bool
    detail: str


# ------------------------------------------------------------------ Reactive Resume
class RrStatus(Out):
    connected: bool
    base_url: str | None
    default_url: str


class RrConnected(Out):
    connected: bool
    base_url: str


class RrResume(Out):
    id: str
    name: str
    updated_at: str | None
    slug: str | None


class RrImported(Out):
    cv: dict


class RrPushed(Out):
    id: str
    url: str


class RrPdf(Out):
    pdf_b64: str


# ------------------------------------------------------------------ mail
class MailboxTest(Out):
    ok: bool
    messages: int


class GmailStatus(Out):
    configured: bool
    redirect_uri: str
    scope: str


class SyncRun(Out):
    id: int
    status: str
    at: dt.datetime
    finished_at: dt.datetime | None
    error: str | None
    stats: dict


class LinkedJob(Out):
    id: int
    title: str


class MailEventOut(Out):
    id: int
    category: str
    company: str | None
    role: str | None
    location: str | None
    event_date: str | None
    summary: str | None
    subject: str | None
    sender: str | None
    received_at: dt.datetime | None
    confidence: float
    classifier: str
    status: str
    company_id: int | None
    company_known: str | None
    job_id: int | None
    job: LinkedJob | None
    suggested_stage: str | None
    archived: bool


class MailCounts(Out):
    category: dict[str, int]
    status: dict[str, int]


class MailEventsOut(Out):
    items: list[MailEventOut]
    counts: MailCounts


class MailMessage(Out):
    subject: str | None
    sender: str | None
    date: str | None
    body: str


def doc(model, status: int = 200) -> dict:
    """`responses=doc(Model)` on a route."""
    return {status: {"model": model}}
