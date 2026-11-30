"""Job search on Postgres.

 keyword   : weighted full-text (title A > location C > description D) with ontology synonyms ("flutter" -> dart, mobile, ios, android…),
             phrase / exclusion / field operators, and trigram typo tolerance.
 semantic  : pgvector cosine similarity between the query embedding and each posting's embedding (local ONNX model).
 hybrid    : both, fused with Reciprocal Rank Fusion (default).

Query language (all optional, combinable with the structured filters):
    flutter developer          words are OR-ed with coverage scoring; generic words (developer, engineer…) count less
    "machine learning"         exact phrase (required)
    -java  or  -"sales"        exclude
    title:react company:adyen location:utrecht skill:docker      field operators
"""

import re
import time

from sqlalchemy.orm import Session

from app.crawler import search as onto
from app.repositories import search as repo
from app.schemas.search import Mode, SearchParams, Sort  # noqa: F401 (the search vocabulary, for callers)

from . import embedding_service, geo

FIELD_RE = re.compile(r'\b(title|company|location|skill):("[^"]+"|\S+)', re.I)
PHRASE_RE = re.compile(r'"([^"]+)"')
EXCL_RE = re.compile(r'(?:^|\s)-("[^"]+"|[\w][\w.+#-]*)')


def parse_query(q: str) -> dict:
    q = q or ""
    fields = [(m.group(1).lower(), m.group(2).strip('"')) for m in FIELD_RE.finditer(q)]
    q = FIELD_RE.sub(" ", q)
    excl = [e.strip('"') for e in EXCL_RE.findall(q)]
    q = EXCL_RE.sub(" ", q)
    phrases = PHRASE_RE.findall(q)
    q = PHRASE_RE.sub(" ", q)
    return {"text": re.sub(r"\s+", " ", q).strip(), "phrases": phrases, "excl": excl, "fields": fields}


def _near(p: SearchParams) -> list[str] | None:
    """The cities within the asked radius; None when there is no radius search or the city is unknown (then: exact match only)."""
    return geo.within(p.near, p.radius_km) if p.near and p.radius_km else None


def _semantic(db: Session, p: SearchParams, near, pq: dict, qtext: str, min_sim=0.6):
    if not embedding_service.available() or not qtext.strip():
        return []
    rows = repo.semantic_candidates(db, p, near, pq, str(embedding_service.embed_query(qtext)))
    return [r for r in rows if r["sim"] >= min_sim]


def facets(db: Session, ids: list[int]) -> dict:
    return repo.facets(db, ids)


def run(db: Session, p: SearchParams) -> dict:
    """-> {ids (ordered, capped), relevance{id: 0-100}, matched{id: [why]}, info{...}}. Pagination/serialisation happen in jobs_service."""
    t0 = time.time()
    pq = parse_query(p.q)
    sort = p.sort or ("relevance" if p.q.strip() else "newest")
    qtext = pq["text"] or " ".join(pq["phrases"])
    groups = onto.parse(qtext) if qtext else []
    exact = p.mode == "exact"
    if exact:  # only the words you typed (plain plural stem allowed): no synonyms, no related roles, no typo tolerance, no embeddings
        groups = [
            dict(g, strong=[t for t in g["strong"] if t == g["label"] or t == onto._stem(g["label"])], related=[])
            for g in groups
        ]
    has_terms = bool(groups)
    info = {
        "groups": [g["label"] for g in groups],
        "mode": p.mode,
        "semantic": False,
        "operators": {"phrases": pq["phrases"], "exclude": pq["excl"], "fields": pq["fields"]},
    }
    relevance, matched = {}, {}
    if not has_terms:  # browse / operator-only
        ids = repo.browse_ids(db, p, _near(p), pq, sort if sort in repo.ORDERS else "newest")
        info["took_ms"] = round((time.time() - t0) * 1000)
        return {"ids": list(ids), "relevance": relevance, "matched": matched, "info": info, "sort": sort}

    kw_scores: dict[int, float] = {}
    if p.mode in ("hybrid", "keyword", "exact"):
        for r in repo.keyword_candidates(db, p, _near(p), pq, groups, fuzzy=not exact):
            if exact:  # every typed word must really appear (generic ones like "developer" may be missing)
                hay = f"{r['title']} {r['company']} {r['location']} {r['description']}".lower()
                if not all(any(onto._hit(t, hay) for t in g["strong"]) for g in groups if not g["generic"]):
                    continue
            s, why = onto.score(
                groups, r["title"] or "", r["company"] or "", r["location"] or "", r["description"] or ""
            )
            if s >= 25:
                kw_scores[r["id"]] = s + float(r["kw"] or 0)
                relevance[r["id"]] = s
                matched[r["id"]] = why
    sem_sim: dict[int, float] = {}
    if p.mode in ("hybrid", "semantic"):
        sem = _semantic(db, p, _near(p), pq, qtext)
        info["semantic"] = bool(sem) or embedding_service.available()
        sem_sim = {r["id"]: float(r["sim"]) for r in sem}
        for i, sim in sem_sim.items():
            if i not in relevance:  # found only by meaning, not by words
                relevance[i] = round(min(100, max(0, (sim - 0.5) / 0.4 * 100)))
                matched[i] = ["similar meaning"]
            elif relevance[i] < 100:
                relevance[i] = min(100, relevance[i] + 8)
    k = 60
    kw_rank = {i: n for n, i in enumerate(sorted(kw_scores, key=lambda x: -kw_scores[x]))}
    sem_rank = {i: n for n, i in enumerate(sorted(sem_sim, key=lambda x: -sem_sim[x]))}
    fused = {
        i: (1 / (k + kw_rank[i]) if i in kw_rank else 0) + (1 / (k + sem_rank[i]) if i in sem_rank else 0)
        for i in set(kw_rank) | set(sem_rank)
    }
    ids = sorted(fused, key=lambda i: -fused[i])
    if sort in repo.ORDERS and ids:  # explicit date/salary order among the matches
        ids = repo.ordered_ids(db, ids, sort)
    info["took_ms"] = round((time.time() - t0) * 1000)
    return {"ids": ids, "relevance": relevance, "matched": matched, "info": info, "sort": sort}
