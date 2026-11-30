from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.responses import AnalyticsOut, doc
from app.usecases import analytics as uc

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", summary="Market dashboard data (cached 5 minutes)", responses=doc(AnalyticsOut))
def overview(
    days: int = Query(90, ge=7, le=365), category: str = "tech", kind: str | None = None, db: Session = Depends(get_db)
):
    return uc.overview(days=days, category=category, kind=kind, db=db)
