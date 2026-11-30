"""The public company directory."""

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.models import Company, Job


def directory(db: Session, q: str, city: str, hiring: bool, sponsor: bool, page: int, limit: int):
    """((Company, open job count) rows, total), the employers with most openings first."""
    cnt = (
        select(Job.company_id.label("cid"), func.count().label("n"))
        .where(Job.status == "open")
        .group_by(Job.company_id)
        .subquery()
    )
    stmt = select(Company, func.coalesce(cnt.c.n, 0)).outerjoin(cnt, cnt.c.cid == Company.id)
    if q:
        stmt = stmt.where(or_(Company.name.ilike(f"%{q}%"), Company.description.ilike(f"%{q}%")))
    if city:
        stmt = stmt.where(Company.city.ilike(f"%{city}%"))
    if sponsor:
        stmt = stmt.where(Company.sponsor_status.in_(("recognised", "possible")))
    if hiring:
        stmt = stmt.where(func.coalesce(cnt.c.n, 0) > 0)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(
        stmt.order_by(func.coalesce(cnt.c.n, 0).desc(), Company.name).offset((page - 1) * limit).limit(limit)
    ).all()
    return rows, total


def open_job_count(db: Session, company_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Job).where(Job.company_id == company_id, Job.status == "open"))


def hiring_countries_count(db: Session, codes: list[str]) -> dict[str, int]:
    """Known employers per country."""
    return dict(
        db.execute(
            text("SELECT country, count(*) FROM companies WHERE country = ANY(:c) GROUP BY 1"), {"c": codes}
        ).all()
    )
