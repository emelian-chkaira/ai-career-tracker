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


def doc(model, status: int = 200) -> dict:
    """`responses=doc(Model)` on a route."""
    return {status: {"model": model}}
