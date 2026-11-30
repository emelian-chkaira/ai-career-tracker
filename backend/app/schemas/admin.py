"""Request bodies of /admin."""
from sqlalchemy import text
from pydantic import BaseModel


class TaskIn(BaseModel):
    kind: str
    payload: dict = {}


class BoardPlanIn(BaseModel):
    sites: list[str] = []
    terms: list[str] = []
    countries: list[str] = []


class ScheduleIn(BaseModel):
    enabled: bool = True
    days: list[int] = [0, 1, 2, 3, 4, 5, 6]
    start: str = "00:00"
    end: str = "24:00"
    tz: str = "Europe/Amsterdam"
    revisit_hours: int = 12
    parallel: int = 20


class PerfIn(BaseModel):
    browser_slots: int = 5
    scan_threads: int = 16
    page_wait_ms: int = 3000
    ats_first: bool = True
    internship_pass: bool = True


class PolicyIn(BaseModel):
    countries: list[str] | None = None            # ISO codes to store jobs for; None = keep the current list
    keep_remote: bool | None = None
    keep_domains: list[str] = []
    keep_sectors: list[str] | None = None
    fields_mode: str | None = None                 # auto (from accounts' profiles and CVs) | manual | all
    max_job_age_days: int = 0
    delete_expired_after_days: int = 0


class CompanyPatch(BaseModel):
    name: str | None = None
    website: str | None = None
    careers_url: str | None = None
    notes: str | None = None


class BulkCompanies(BaseModel):
    text: str
    scan: bool = True


class JobBulk(BaseModel):
    action: str                                   # delete | expire | reopen
    ids: list[int] = []                           # explicit selection ...
    all_matching: bool = False                    # ... or everything the filters below match
    q: str | None = None
    status: str | None = None
    domain: str | None = None
    company_id: int | None = None
    older_than_days: int | None = None
    country: str | None = None
    city: str | None = None
    sector: str | None = None
    work_mode: str | None = None
    source: str | None = None
    confirm: bool = False
