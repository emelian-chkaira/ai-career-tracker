"""The shapes Outreach answers with."""

from pydantic import Field

from app.schemas.outreach import OutreachFilters
from app.schemas.responses import Out


class CvFile(Out):
    name: str
    size: int


class OutreachStatus(Out):
    gmail: list[str]
    ai: bool
    ai_external: bool
    has_cv_profile: bool
    cv_file: CvFile | None
    sent_today: int
    daily_cap: int
    signature: str
    hunter: bool
    web: bool
    checker: bool
    follow_ups_due: int


class CvStored(Out):
    ok: bool
    size: int


class CompanyContactState(Out):
    sent: int
    drafts: int
    replied: bool
    last: str | None
    found: int


class OutreachCompanyRow(Out):
    id: int
    name: str
    city: str | None
    country: str | None
    website: str | None
    jobs: int
    outreach: CompanyContactState | None


class FoundAddress(Out):
    email: str
    kind: str
    source: str
    name: str
    note: str
    where: str
    own_domain: bool
    check: str
    dead: bool


class Link(Out):
    label: str
    url: str


class Contacts(Out):
    found_at: str
    domain: str | None
    emails: list[FoundAddress]
    notes: list[str]
    links: list[Link]


class OutreachAnswer(Out):
    sender: str = Field(alias="from")
    subject: str
    at: str
    kind: str  # reply | auto | bounce
    link: str


class OutreachMessage(Out):
    id: str
    company_id: int
    company: str
    job_id: int | None
    to: str
    to_name: str
    sender: str = Field(alias="from")
    subject: str
    body: str
    status: str
    attached_cv: bool
    created_at: str
    sent_at: str | None
    follow_up_of: str | None
    replied: bool
    followed_up: bool
    follow_up_due: bool
    answers: list[OutreachAnswer]


class CompanyJob(Out):
    id: int
    title: str
    url: str
    location: str | None
    job_type: str | None


class OutreachCompany(Out):
    id: int
    name: str
    city: str | None
    country: str | None
    website: str | None
    careers_url: str | None
    description: str
    jobs: list[CompanyJob]
    contacts: Contacts | None
    messages: list[OutreachMessage]


class DraftOut(Out):
    subject: str
    body: str
    warnings: list[str]


class RepliesChecked(Out):
    checked: int
    replied: int
    automatic: int
    bounced: int
    errors: int


class CountryCount(Out):
    code: str
    name: str
    companies: int


class SourceCounts(Out):
    following: int
    pipeline: int


class CampaignOptions(Out):
    countries: list[CountryCount]
    domains: list[str]
    sources: SourceCounts
    preferred: OutreachFilters  # what follows from the user's job preferences


class MatchSample(Out):
    id: int
    name: str
    city: str | None
    interns: int


class MatchCount(Out):
    total: int
    known_tech: int
    unsearched: int
    sample: list[MatchSample]


class OutreachTask(Out):
    kind: str
    running: bool
    total: int
    done: int
    current: str
    note: str
    errors: list[str]


class OutreachTaskState(Out):
    task: OutreachTask | None


class ListRow(Out):
    company_id: int
    company: str
    city: str | None
    country: str | None
    website: str | None
    to: str | None
    verdict: str | None
    emails: list[FoundAddress]
    intern_title: str | None
    tech: str
    status: str
    note: str
    included: bool


class Template(Out):
    subject: str
    body: str


class CampaignList(Out):
    rows: list[ListRow]
    template: Template
    problems: list[str]
    filters: OutreachFilters | None  # the last search
    hunter_waiting: int
    web_waiting: int
    check_waiting: int


class TemplateSaved(Out):
    problems: list[str]


class Preview(Out):
    subject: str
    body: str
    to: str | None


class ServiceAccount(Out):
    key: bool
    left: int | None


class AdvertOptions(Out):
    words: list[str]
    unavailable: str | None
