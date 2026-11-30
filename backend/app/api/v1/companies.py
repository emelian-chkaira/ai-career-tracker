from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.responses import CompanyOut, CompanyPage, doc
from app.usecases import companies as uc

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("", responses=doc(CompanyPage))
def list_companies(
    q: str = "",
    city: str = "",
    hiring: bool = False,
    sponsor: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return uc.list_companies(q=q, city=city, hiring=hiring, sponsor=sponsor, page=page, limit=limit, db=db)


@router.get("/{cid}", responses=doc(CompanyOut))
def company(cid: int, db: Session = Depends(get_db)):
    return uc.company(cid=cid, db=db)
