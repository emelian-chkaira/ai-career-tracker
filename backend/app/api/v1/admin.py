"""Crawler / operator endpoints (open to any signed-in user unless CAREERS_OPEN_CRAWLER=false; user management and deletes stay admin-only). They only ENQUEUE work; the worker process executes it."""

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import admin_user, operator_user
from app.models import User
from app.schemas.admin import BoardPlanIn, BulkCompanies, CompanyPatch, JobBulk, PerfIn, PolicyIn, ScheduleIn, TaskIn
from app.schemas.responses import AdminUserOut, Changed, CrawlTaskOut, Ok, OkStatus, TaskRef, TaskState, doc
from app.schemas.responses_admin import (
    AdminCompanyPage,
    AdminJobPage,
    AdminStats,
    BoardPlan,
    BoardsOverview,
    BulkAdded,
    CrawlSteps,
    Created,
    FilterOptions,
    PerfOut,
    PolicyOut,
    Removed,
    ScheduleNow,
    SourceHealth,
    WorkerView,
)
from app.usecases import admin as uc

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(operator_user)])


@router.post("/tasks", status_code=202, responses=doc(TaskState, 202))
def create_task(body: TaskIn, db: Session = Depends(get_db)):
    return uc.create_task(body=body, db=db)


@router.get("/tasks", responses=doc(list[CrawlTaskOut]))
def tasks(db: Session = Depends(get_db)):
    return uc.tasks(db=db)


@router.get("/stats", responses=doc(AdminStats))
def stats(db: Session = Depends(get_db)):
    return uc.stats(db=db)


@router.get(
    "/pipeline",
    summary="The crawler step by step: what each step does, when it runs, and what it did lately",
    responses=doc(CrawlSteps),
)
def pipeline(db: Session = Depends(get_db)):
    return uc.pipeline(db=db)


@router.get(
    "/worker",
    summary="Live view of the crawler worker: throughput, backlog and the latest scans",
    responses=doc(WorkerView),
)
def worker(db: Session = Depends(get_db)):
    return uc.worker(db=db)


@router.get(
    "/policy",
    summary="The storage policy in effect (env defaults + overrides saved from the Crawler page)",
    responses=doc(PolicyOut),
)
def policy(db: Session = Depends(get_db)):
    return uc.policy(db=db)


@router.get(
    "/boards",
    summary="EXPERIMENTAL job boards: are they on, each board's health, and what the next search will look for",
    responses=doc(BoardsOverview),
)
def boards_overview(db: Session = Depends(get_db)):
    return uc.boards_overview(db=db)


@router.post(
    "/boards/plan",
    summary="Preview a board search with your own terms / countries / boards (nothing runs)",
    responses=doc(BoardPlan),
)
def boards_plan(body: BoardPlanIn, db: Session = Depends(get_db)):
    return uc.boards_plan(body=body, db=db)


@router.get(
    "/schedule",
    summary="When the crawler visits career sites on its own, and whether that is now",
    responses=doc(ScheduleNow),
)
def get_schedule(db: Session = Depends(get_db)):
    return uc.get_schedule(db=db)


@router.put(
    "/schedule",
    dependencies=[Depends(admin_user)],
    summary="Save the crawl schedule (the worker follows it within seconds)",
    responses=doc(ScheduleNow),
)
def put_schedule(body: ScheduleIn, db: Session = Depends(get_db)):
    return uc.put_schedule(body=body, db=db)


@router.get(
    "/perf",
    summary="How hard the crawler works: browser slots, scan threads, page wait, shortcuts",
    responses=doc(PerfOut),
)
def get_perf(db: Session = Depends(get_db)):
    return uc.get_perf(db=db)


@router.put(
    "/perf",
    dependencies=[Depends(admin_user)],
    summary="Save the crawler's speed settings (the worker follows within seconds)",
    responses=doc(PerfOut),
)
def put_perf(body: PerfIn, db: Session = Depends(get_db)):
    return uc.put_perf(body=body, db=db)


@router.delete(
    "/perf", dependencies=[Depends(admin_user)], summary="Back to the default speed settings", responses=doc(PerfOut)
)
def reset_perf(db: Session = Depends(get_db)):
    return uc.reset_perf(db=db)


@router.put(
    "/policy",
    dependencies=[Depends(admin_user)],
    summary="Save the storage policy (takes effect for the API and the worker within seconds)",
    responses=doc(PolicyOut),
)
def set_policy(body: PolicyIn, db: Session = Depends(get_db)):
    return uc.set_policy(body=body, db=db)


@router.delete(
    "/policy",
    dependencies=[Depends(admin_user)],
    summary="Drop the saved overrides and go back to the environment defaults",
    responses=doc(PolicyOut),
)
def reset_policy(db: Session = Depends(get_db)):
    return uc.reset_policy(db=db)


@router.get(
    "/maintenance/{action}/preview",
    summary="How many rows an action would affect right now (changes nothing)",
    responses=doc(dict[str, int]),
)
def maintenance_preview(action: str, db: Session = Depends(get_db)):
    return uc.maintenance_preview(action=action, db=db)


@router.post(
    "/maintenance/{action}",
    dependencies=[Depends(admin_user)],
    summary="Housekeeping: backfill_domains | purge | prune | clear_jobs | clear_all (destructive ones need confirm=true)",
    responses=doc(dict[str, int]),
)
def maintenance(action: str, body: dict | None = None, db: Session = Depends(get_db)):
    return uc.maintenance(action=action, body=body, db=db)


@router.get("/users", dependencies=[Depends(admin_user)], responses=doc(list[AdminUserOut]))
def users(db: Session = Depends(get_db)):
    return uc.users(db=db)


@router.patch("/users/{uid}", dependencies=[Depends(admin_user)], responses=doc(Ok))
def update_user(uid: str, body: dict, db: Session = Depends(get_db)):
    return uc.update_user(uid=uid, body=body, db=db)


@router.post("/companies", status_code=201, responses=doc(Created, 201))
def add_company(body: dict, db: Session = Depends(get_db)):
    return uc.add_company(body=body, db=db)


@router.delete("/companies/{cid}", status_code=204, dependencies=[Depends(admin_user)])
def delete_company(cid: int, db: Session = Depends(get_db)):
    return uc.delete_company(cid=cid, db=db)


@router.get(
    "/source-health",
    summary="How healthy is the crawl: per-ATS coverage, failing and stale companies",
    responses=doc(SourceHealth),
)
def source_health(db: Session = Depends(get_db)):
    return uc.source_health(db=db)


@router.get(
    "/filters", summary="Values to filter the Companies and Jobs lists by, with counts", responses=doc(FilterOptions)
)
def filters(db: Session = Depends(get_db)):
    return uc.filters(db=db)


@router.get("/companies", summary="Browse the companies the crawler knows", responses=doc(AdminCompanyPage))
def list_companies(
    q: str | None = None,
    status: str | None = None,
    country: str | None = None,
    city: str | None = None,
    source: str | None = None,
    sort: str = "name",
    page: int = 1,
    limit: int = 25,
    db: Session = Depends(get_db),
):
    return uc.list_companies(
        q=q, status=status, country=country, city=city, source=source, sort=sort, page=page, limit=limit, db=db
    )


@router.patch(
    "/companies/{cid}",
    summary="Edit a company. Changing the careers URL clears the saved ATS and schedules a re-scan.",
    responses=doc(Ok),
)
def patch_company(cid: int, body: CompanyPatch, db: Session = Depends(get_db)):
    return uc.patch_company(cid=cid, body=body, db=db)


@router.post(
    "/companies/{cid}/scan", status_code=202, summary="Queue a re-scan of one company now", responses=doc(TaskRef, 202)
)
def scan_one(cid: int, db: Session = Depends(get_db)):
    return uc.scan_one(cid=cid, db=db)


@router.post(
    "/companies/bulk",
    status_code=201,
    summary="Add many companies at once: one per line as 'Name', 'Name, website' or 'Name | website' (or just a website)",
    responses=doc(BulkAdded, 201),
)
def bulk_companies(body: BulkCompanies, db: Session = Depends(get_db)):
    return uc.bulk_companies(body=body, db=db)


@router.get("/jobs", summary="Browse stored jobs", responses=doc(AdminJobPage))
def list_jobs(
    q: str | None = None,
    status: str | None = "open",
    domain: str | None = None,
    company_id: int | None = None,
    older_than_days: int | None = None,
    country: str | None = None,
    city: str | None = None,
    sector: str | None = None,
    work_mode: str | None = None,
    source: str | None = None,
    sort: str = "newest",
    page: int = 1,
    limit: int = 25,
    db: Session = Depends(get_db),
):
    return uc.list_jobs(
        q=q,
        status=status,
        domain=domain,
        company_id=company_id,
        older_than_days=older_than_days,
        country=country,
        city=city,
        sector=sector,
        work_mode=work_mode,
        source=source,
        sort=sort,
        page=page,
        limit=limit,
        db=db,
    )


@router.post(
    "/jobs/bulk",
    summary="Delete / expire / reopen the selected jobs (or all jobs matching the filters). Deleting is admin-only.",
    responses=doc(Changed),
)
def jobs_bulk(body: JobBulk, user: User = Depends(operator_user), db: Session = Depends(get_db)):
    return uc.jobs_bulk(body=body, user=user, db=db)


@router.get(
    "/export/{what}.csv",
    summary="Download jobs or companies as CSV",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}, "description": "The file"}},
)
def export(what: str, db: Session = Depends(get_db)):
    return StreamingResponse(
        uc.export_csv(what=what, db=db),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={what}.csv"},
    )


@router.post(
    "/tasks/{tid}/cancel",
    summary="Stop a task: a queued one never starts, a running or paused one stops at its next step",
    responses=doc(OkStatus),
)
def cancel_task(tid: int, db: Session = Depends(get_db)):
    return uc.cancel_task(tid=tid, db=db)


@router.post(
    "/tasks/{tid}/pause",
    summary="Pause a running task at its next step (it keeps what it has done)",
    responses=doc(OkStatus),
)
def pause_task(tid: int, db: Session = Depends(get_db)):
    return uc.pause_task(tid=tid, db=db)


@router.post("/tasks/{tid}/resume", summary="Carry on with a paused task", responses=doc(OkStatus))
def resume_task(tid: int, db: Session = Depends(get_db)):
    return uc.resume_task(tid=tid, db=db)


@router.delete("/tasks", summary="Remove finished and failed tasks from the history", responses=doc(Removed))
def clear_tasks(db: Session = Depends(get_db)):
    return uc.clear_tasks(db=db)
