"""The SQL of job search: filters, full-text and vector candidates, ordering and facet counts. Ranking is in services/search_service.py.

Every value from a request reaches SQL as a bound parameter; only fixed fragments are put into the statement text."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.crawler import places
from app.schemas.search import SearchParams

ALT_CITY = "EXISTS (SELECT 1 FROM jsonb_array_elements(j.alternates) alt WHERE lower(alt->>'city') = ANY(:{0}))"  # the same role in another city counts there too


def _filters(p: SearchParams, near: list[str] | None) -> tuple[str, dict]:
    w, a = ["j.status = :status"], {"status": p.status}
    if p.category and not p.sector:
        w.append("j.category = :category")
        a["category"] = p.category
    if p.sector:
        w.append("j.sector = ANY(:sectors)")
        a["sectors"] = p.sector
    if p.country or p.region:
        cs = places.expand(p.country, p.region)
        a["countries"] = cs or ["--"]
        if p.remote_open:
            w.append(
                "(j.countries && CAST(:countries AS varchar[]) OR (j.work_mode = 'remote' AND j.remote_scope = ANY(:scopes)))"
            )
            a["scopes"] = places.scopes_for(cs)
        else:
            w.append("j.countries && CAST(:countries AS varchar[])")
    if p.work_mode:
        w.append("j.work_mode = ANY(:modes)")
        a["modes"] = p.work_mode
    if p.near_cities and not p.city and not p.near:
        w.append("(lower(j.city) = ANY(:mycities) OR j.remote OR " + ALT_CITY.format("mycities") + ")")
        a["mycities"] = [c.lower() for c in p.near_cities]
    if p.kind == "internship":
        w.append("j.job_type IN ('internship','traineeship')")
    elif p.kind == "job":
        w.append("j.job_type NOT IN ('internship','traineeship')")
    if p.job_type:
        w.append("j.job_type = ANY(:job_types)")
        a["job_types"] = p.job_type
    if p.domain:
        w.append("j.domain = ANY(:domains)")
        a["domains"] = p.domain
    if p.language:
        w.append("j.language = ANY(:langs)")
        a["langs"] = p.language
    if p.city:
        w.append("(lower(j.city) = ANY(:cities) OR " + ALT_CITY.format("cities") + ")")
        a["cities"] = [c.lower() for c in p.city]
    if p.near and p.radius_km:
        if near is not None:
            w.append("(lower(j.city) = ANY(:near) OR j.remote OR " + ALT_CITY.format("near") + ")")
            a["near"] = near
        else:
            w.append("lower(j.city) = :nearone")
            a["nearone"] = p.near.strip().lower()  # unknown city: exact match only
    if p.location:
        w.append("j.location ILIKE :loc")
        a["loc"] = f"%{p.location}%"
    if p.remote is not None:
        w.append("j.remote = :remote")
        a["remote"] = p.remote
    if p.sponsor:
        w.append("c.sponsor_status IN ('recognised','possible')")
    if p.company_id:
        w.append("j.company_id = :cid")
        a["cid"] = p.company_id
    if p.days:
        w.append("j.posted_at >= current_date - make_interval(days => :days)")
        a["days"] = p.days  # an unknown date is never "recent"
    if p.min_salary:
        w.append("(CASE WHEN j.salary_period='year' THEN j.salary_min/12 ELSE j.salary_min END) >= :minsal")
        a["minsal"] = p.min_salary
    if p.skills:
        if p.skills_mode == "all":
            w.append("(SELECT count(*) FROM job_skills s WHERE s.job_id=j.id AND s.skill = ANY(:skills)) = :nskills")
            a["nskills"] = len(set(s.lower() for s in p.skills))
        else:
            w.append("EXISTS (SELECT 1 FROM job_skills s WHERE s.job_id=j.id AND s.skill = ANY(:skills))")
        a["skills"] = [s.lower() for s in p.skills]
    return " AND ".join(w), a


def _operator_sql(pq: dict) -> tuple[list[str], dict]:
    w, a = [], {}
    for i, ph in enumerate(pq["phrases"]):
        w.append(f"j.search_vector @@ phraseto_tsquery('english', :ph{i})")
        a[f"ph{i}"] = ph
    for i, ex in enumerate(pq["excl"]):
        w.append(f"NOT (j.search_vector @@ phraseto_tsquery('english', :ex{i}))")
        a[f"ex{i}"] = ex
    for i, (f, v) in enumerate(pq["fields"]):
        a[f"f{i}"] = f"%{v}%"
        if f == "title":
            w.append(f"j.title ILIKE :f{i}")
        elif f == "company":
            w.append(f"c.name ILIKE :f{i}")
        elif f == "location":
            w.append(f"(j.location ILIKE :f{i} OR j.city ILIKE :f{i})")
        elif f == "skill":
            w.append(f"EXISTS (SELECT 1 FROM job_skills s WHERE s.job_id=j.id AND s.skill = lower(:fs{i}))")
            a[f"fs{i}"] = v
    return w, a


def _or_tsq(terms: list[str], prefix: str, a: dict) -> str | None:
    parts = []
    for i, t in enumerate(dict.fromkeys(x for x in terms if x and len(x) > 1)):
        k = f"{prefix}{i}"
        a[k] = t
        parts.append(f"phraseto_tsquery('english', :{k})")
    return " || ".join(parts) if parts else None


BASE = "FROM jobs j JOIN companies c ON c.id = j.company_id"
ORDERS = {
    "newest": "j.posted_at DESC NULLS LAST, j.first_seen DESC, j.id DESC",
    "oldest": "j.posted_at ASC NULLS LAST, j.id ASC",  # unknown dates go last either way
    "salary": "(CASE WHEN j.salary_period='year' THEN j.salary_min/12 ELSE j.salary_min END) DESC NULLS LAST, j.id DESC",
}


def keyword_candidates(db: Session, p: SearchParams, near, pq: dict, groups: list[dict], limit=800, fuzzy=True):
    """Full-text (and typo tolerant) matches with a first rank."""
    where, args = _filters(p, near)
    ow, oa = _operator_sql(pq)
    args.update(oa)
    conds = list(ow)
    rank_expr = "0"
    specific = [g for g in groups if not g["generic"]] or groups
    strong = [t for g in specific for t in g["strong"]]
    related = [t for g in specific for t in g["related"]]
    tsq_s = _or_tsq(strong, "s", args)
    tsq_r = _or_tsq(related, "r", args)
    if tsq_s or tsq_r:
        full = " || ".join(x for x in (tsq_s, tsq_r) if x)
        typo = []
        for i, g in enumerate(specific):
            if fuzzy and len(g["label"]) >= 5:
                args[f"ty{i}"] = g["label"]
                typo.append(f":ty{i} <% j.title")
        conds.append("(j.search_vector @@ (" + full + ")" + ("".join(" OR " + t for t in typo)) + ")")
        rank_expr = (
            f"ts_rank_cd(j.search_vector, {tsq_s}, 32) * 2"
            + (f" + ts_rank_cd(j.search_vector, {tsq_r}, 32) * 0.5" if tsq_r else "")
            if tsq_s
            else f"ts_rank_cd(j.search_vector, {tsq_r}, 32) * 0.5"
        )
    if conds:
        where += " AND " + " AND ".join(conds)
    sql = f"SELECT j.id, j.title, c.name AS company, j.location, left(j.description, 4000) AS description, ({rank_expr}) AS kw {BASE} WHERE {where} ORDER BY kw DESC, j.posted_at DESC NULLS LAST LIMIT {limit}"
    return db.execute(text(sql), args).mappings().all()


def semantic_candidates(db: Session, p: SearchParams, near, pq: dict, vector: str, limit=150):
    """The postings closest in meaning to the query vector, with their similarity."""
    where, args = _filters(p, near)
    ow, oa = _operator_sql(pq)
    args.update(oa)
    if ow:
        where += " AND " + " AND ".join(ow)
    args["qv"] = vector
    sql = f"SELECT j.id, 1 - (j.embedding <=> CAST(:qv AS vector)) AS sim {BASE} WHERE {where} AND j.embedding IS NOT NULL ORDER BY j.embedding <=> CAST(:qv AS vector) LIMIT {limit}"
    return db.execute(text(sql), args).mappings().all()


def browse_ids(db: Session, p: SearchParams, near, pq: dict, sort: str, limit=5000):
    """Everything that passes the filters, in one of ORDERS."""
    order = ORDERS[sort]
    where, args = _filters(p, near)
    ow, oa = _operator_sql(pq)
    args.update(oa)
    if ow:
        where += " AND " + " AND ".join(ow)
    return db.execute(text(f"SELECT j.id {BASE} WHERE {where} ORDER BY {order} LIMIT {limit}"), args).scalars().all()


def ordered_ids(db: Session, ids: list[int], sort: str) -> list[int]:
    return list(
        db.execute(text(f"SELECT j.id FROM jobs j WHERE j.id = ANY(:ids) ORDER BY {ORDERS[sort]}"), {"ids": ids})
        .scalars()
        .all()
    )


def facets(db: Session, ids: list[int]) -> dict:
    if not ids:
        return {
            k: []
            for k in (
                "category",
                "sector",
                "country",
                "work_mode",
                "job_type",
                "domain",
                "city",
                "language",
                "skills",
                "companies",
                "sponsor",
                "remote",
            )
        }
    a = {"ids": ids[:5000]}

    def g(col):
        return [
            dict(value=r[0], count=r[1])
            for r in db.execute(
                text(
                    f"SELECT {col}, count(*) n FROM jobs j WHERE j.id = ANY(:ids) AND {col} IS NOT NULL GROUP BY {col} ORDER BY n DESC LIMIT 15"
                ),
                a,
            ).all()
        ]

    return {
        "category": g("j.category"),
        "sector": g("j.sector"),
        "work_mode": g("j.work_mode"),
        "country": [
            dict(value=r[0], count=r[1])
            for r in db.execute(
                text(
                    "SELECT c, count(*) n FROM jobs j, unnest(j.countries) c WHERE j.id = ANY(:ids) GROUP BY c ORDER BY n DESC LIMIT 40"
                ),
                a,
            ).all()
        ],
        "job_type": g("j.job_type"),
        "domain": g("j.domain"),
        "city": g("j.city"),
        "language": g("j.language"),
        "skills": [
            dict(value=r[0], count=r[1])
            for r in db.execute(
                text(
                    "SELECT s.skill, count(*) n FROM job_skills s WHERE s.job_id = ANY(:ids) GROUP BY s.skill ORDER BY n DESC LIMIT 20"
                ),
                a,
            ).all()
        ],
        "companies": [
            dict(id=r[0], value=r[1], count=r[2])
            for r in db.execute(
                text(
                    "SELECT c.id, c.name, count(*) n FROM jobs j JOIN companies c ON c.id=j.company_id WHERE j.id = ANY(:ids) GROUP BY c.id, c.name ORDER BY n DESC LIMIT 10"
                ),
                a,
            ).all()
        ],
        "sponsor": db.execute(
            text(
                "SELECT count(*) FROM jobs j JOIN companies c ON c.id=j.company_id WHERE j.id = ANY(:ids) AND c.sponsor_status IN ('recognised','possible')"
            ),
            a,
        ).scalar(),
        "remote": db.execute(text("SELECT count(*) FROM jobs j WHERE j.id = ANY(:ids) AND j.remote"), a).scalar(),
    }
