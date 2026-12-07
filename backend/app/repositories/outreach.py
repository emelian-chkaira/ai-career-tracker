"""Queries of Outreach: the user's row, the companies that match the filters, and the places addresses come from."""

from sqlalchemy import exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Company, Job, UserJob, UserOutreach
from app.models.mail import MailEvent

STUDENT = ("internship", "traineeship")
# Technology evidence already in the database: a tech vacancy (open or closed), or its own description
TECH_SQL = (
    r"\y(software|saas|cloud (platform|computing|solutions|services)|data (platform|science|analytics|engineering)|"
    r"artificial intelligence|machine learning|cyber ?security|developers?|devops|semiconductors?|embedded systems?|"
    r"robotics|fintech|IT[- ](services|solutions|consultancy|consulting)|ICT)"
)


def locked_row(db: Session, user_id) -> UserOutreach:
    """The user's row, created if needed and locked until the caller commits."""
    db.execute(insert(UserOutreach).values(user_id=user_id, data={}).on_conflict_do_nothing())
    return db.execute(select(UserOutreach).where(UserOutreach.user_id == user_id).with_for_update()).scalar_one()


def cv_info(db: Session, user_id) -> tuple[str, int] | None:
    row = db.execute(
        select(UserOutreach.cv_name, func.length(UserOutreach.cv_pdf)).where(
            UserOutreach.user_id == user_id, UserOutreach.cv_pdf.is_not(None)
        )
    ).first()
    return (row[0] or "CV.pdf", row[1]) if row else None


def _open_jobs():
    return [Job.company_id == Company.id, Job.status == "open"]


def _known_tech():
    tech_job = [Job.company_id == Company.id, Job.domain.is_not(None), Job.domain != "other"]
    return or_(exists().where(*tech_job), func.coalesce(Company.description, "").op("~*")(TECH_SQL))


def _conditions(f, only: list[int] | None, skip: set[int]) -> list:
    cond = [or_(Company.website.is_not(None), Company.careers_url.is_not(None))]
    in_country = [Job.countries.overlap(f.countries)] if f.countries else []
    if f.internships_only or f.domain or f.sectors:  # then the matching posting itself has to be in those countries
        wanted = [*_open_jobs(), *in_country]
        if f.internships_only:
            wanted.append(Job.job_type.in_(STUDENT))
        if f.domain:
            wanted.append(Job.domain == f.domain)
        if f.sectors:
            wanted.append(Job.sector.in_(f.sectors))
        cond.append(exists().where(*wanted))
    elif f.countries:
        cond.append(or_(Company.country.in_(f.countries), exists().where(*_open_jobs(), *in_country)))
    cities = [c.strip() for c in f.city.split(",") if c.strip()]
    if cities:
        cond.append(
            or_(
                *[Company.city.ilike(f"%{c}%") for c in cities],
                exists().where(*_open_jobs(), *in_country, or_(*[Job.city.ilike(f"%{c}%") for c in cities])),
            )
        )
    if f.keyword.strip():
        like = f"%{f.keyword.strip()}%"
        cond.append(
            or_(
                Company.name.ilike(like),
                Company.description.ilike(like),
                exists().where(*_open_jobs(), Job.title.ilike(like)),
            )
        )
    if f.sponsors_only:
        cond.append(Company.sponsor_status.in_(("recognised", "possible")))
    if only is not None:
        cond.append(Company.id.in_(only))
    if skip:
        cond.append(Company.id.not_in(list(skip)))
    return cond


def match(db: Session, f, only: list[int] | None, skip: set[int], limit: int) -> tuple[int, int, list[dict]]:
    """-> (companies matching, how many of them are known to be tech, the first `limit`)."""
    cond = _conditions(f, only, skip)
    total = db.scalar(select(func.count(Company.id)).where(*cond)) or 0
    known = (db.scalar(select(func.count(Company.id)).where(*cond, _known_tech())) or 0) if f.tech_only else total
    first = [_known_tech().desc()] if f.tech_only else []
    jobs = select(func.count(Job.id)).where(*_open_jobs())
    interns = jobs.where(Job.job_type.in_(STUDENT)).scalar_subquery()
    rows = db.execute(
        select(Company.id, Company.name, Company.city, Company.country, interns.label("interns"))
        .where(*cond)
        .order_by(*first, (interns > 0).desc(), jobs.scalar_subquery().desc(), Company.name)
        .limit(limit)
    ).all()
    return total, known, [dict(r._mapping) for r in rows]


def job_countries(db: Session, ids: list[int], countries: list[str]) -> dict[int, str]:
    """For companies based elsewhere: one of the wanted countries where they have an open job."""
    rows = db.execute(
        select(Job.company_id, Job.country).where(
            Job.company_id.in_(ids), Job.status == "open", Job.country.in_(countries)
        )
    ).all()
    return {cid: country for cid, country in rows}


def company_counts(db: Session) -> list[tuple[str, int]]:
    return [
        (code, n)
        for code, n in db.execute(
            select(Company.country, func.count()).group_by(Company.country).order_by(func.count().desc())
        ).all()
    ]


def domains(db: Session) -> list[str]:
    return list(
        db.execute(
            select(Job.domain)
            .where(Job.status == "open", Job.domain.is_not(None))
            .group_by(Job.domain)
            .order_by(func.count().desc())
        ).scalars()
    )


def pipeline_company_ids(db: Session, user_id) -> list[int]:
    return list(
        db.scalars(select(Job.company_id).join(UserJob, UserJob.job_id == Job.id).where(UserJob.user_id == user_id))
        .unique()
        .all()
    )


def companies_with_counts(db: Session, q: str, ids: list[int]) -> list[dict]:
    """Companies whose name contains q; without q, the ones in `ids`."""
    open_jobs = select(func.count(Job.id)).where(*_open_jobs()).scalar_subquery()
    stmt = select(Company.id, Company.name, Company.city, Company.country, Company.website, open_jobs.label("jobs"))
    if q:
        stmt = stmt.where(Company.name.ilike(f"%{q}%")).order_by(func.length(Company.name), Company.name).limit(30)
    else:
        stmt = stmt.where(Company.id.in_(ids))
    return [dict(r._mapping) for r in db.execute(stmt).all()]


def open_jobs_of(db: Session, company_id: int) -> list[dict]:
    rows = db.execute(
        select(Job.id, Job.title, Job.url, Job.location, Job.job_type)
        .where(Job.company_id == company_id, Job.status == "open")
        .order_by(Job.id.desc())
        .limit(40)
    ).all()
    return [dict(r._mapping) for r in rows]


def postings_with_addresses(db: Session, company_id: int) -> list[tuple[str, str, str]]:
    return list(
        db.execute(
            select(Job.title, Job.url, Job.description)
            .where(Job.company_id == company_id, Job.description.ilike("%@%"))
            .limit(400)
        ).all()
    )


def senders(db: Session, user_id, company_id: int, domain: str | None) -> list[tuple]:
    """E-mails in the user's inbox from this company or its domain."""
    cond = [MailEvent.company_id == company_id]
    if domain:
        cond += [
            MailEvent.sender.ilike(f"%@{domain}>%"),
            MailEvent.sender.ilike(f"%@{domain}"),
            MailEvent.sender.ilike(f"%.{domain}>%"),
        ]
    return list(
        db.execute(
            select(MailEvent.sender, MailEvent.subject, MailEvent.received_at)
            .where(MailEvent.user_id == user_id, or_(*cond))
            .limit(200)
        ).all()
    )


def companies_by_id(db: Session, ids: list[int]) -> dict[int, Company]:
    return {c.id: c for c in db.scalars(select(Company).where(Company.id.in_(ids)))}


def student_titles(db: Session, ids: list[int]) -> list[tuple[int, str, str]]:
    """(company, title, country) of open internships, newest first."""
    return list(
        db.execute(
            select(Job.company_id, Job.title, Job.country)
            .where(Job.company_id.in_(ids), Job.status == "open", Job.job_type.in_(STUDENT))
            .order_by(Job.id.desc())
        ).all()
    )


def tech_vacancy_counts(db: Session, ids: list[int]) -> dict[int, int]:
    return {
        cid: n
        for cid, n in db.execute(
            select(Job.company_id, func.count())
            .where(Job.company_id.in_(ids), Job.domain.is_not(None), Job.domain != "other")
            .group_by(Job.company_id)
        ).all()
    }
