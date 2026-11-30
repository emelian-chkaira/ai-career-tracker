from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core import ratelimit
from app.core.db import get_db
from app.core.deps import client_ip, current_user, optional_user
from app.models import User
from app.schemas.jobs import CollectIn, JobOut, SearchOut
from app.schemas.responses import CollectOut, CoverageOut, QueuedTask, SectorsOut, SuggestOut, doc
from app.services import search_service as ss
from app.usecases import jobs as uc

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=SearchOut, summary="Search jobs (full-text + semantic + filters)")
def list_jobs(
    p: Annotated[ss.SearchParams, Query()], db: Session = Depends(get_db), user: User | None = Depends(optional_user)
):
    return uc.list_jobs(p=p, db=db, user=user)


@router.post(
    "/search",
    response_model=SearchOut,
    summary="Same as GET /jobs, parameters in the JSON body (used by saved searches)",
)
def search_post(p: ss.SearchParams, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    return uc.search_post(p=p, db=db, user=user)


@router.get(
    "/sectors",
    summary="Sector presets (label, suggested titles and skills) and countries, with how many open jobs each has",
    responses=doc(SectorsOut),
)
def sectors_list(db: Session = Depends(get_db)):
    return uc.sectors_list(db=db)


@router.get(
    "/coverage",
    summary="How far the crawler is for these countries/regions (default: your preferences): collected, jobs, employers, still to read",
    responses=doc(CoverageOut),
)
def coverage(
    country: list[str] = Query([]),
    region: list[str] = Query([]),
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_user),
):
    return uc.coverage(country=country, region=region, db=db, user=user)


@router.post(
    "/coverage/collect",
    summary="Ask the crawler to start collecting these countries (signed-in users; admins only when the crawler is closed)",
    responses=doc(CollectOut),
)
def collect(body: CollectIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.collect(body=body, db=db, user=user)


@router.get("/suggest", summary="Autocomplete: skills, companies, job titles, concepts", responses=doc(SuggestOut))
def suggest(q: str = Query("", max_length=60), db: Session = Depends(get_db)):
    return uc.suggest(q=q, db=db)


@router.post(
    "/live-search",
    summary="Ask the worker to re-read the most relevant companies' career pages right now",
    responses=doc(QueuedTask),
)
def live_search(request: Request, q: str = Query(..., min_length=2, max_length=120), db: Session = Depends(get_db)):
    if not ratelimit.allow("live:" + client_ip(request), 6, 120):
        raise HTTPException(429, "live search is rate limited")
    return uc.live_search(q=q, db=db)


@router.get("/{job_id}", response_model=JobOut)
def job_detail(job_id: int, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    return uc.job_detail(job_id=job_id, db=db, user=user)
