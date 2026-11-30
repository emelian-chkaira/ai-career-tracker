"""What the /cv endpoints do. No web framework here: routes call these."""

import base64

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.cvtools import cv as cvmod
from app.cvtools import gaps, latexcv
from app.repositories import jobs as job_repo
from app.schemas.cv import AiReq, CvReq, GapsReq, LetterPdfReq, PdfReq, PreviewReq


def _job(db: Session, jid: int) -> dict:
    j = job_repo.with_company(db, jid)
    if not j:
        raise AppError(404, "job not found")
    if len(j.description or "") < 200:
        from app.crawler import discovery

        try:
            d = discovery.fetch_detail(j.url)
            if d.get("gone"):
                from app.services import ingest_service as ing

                ing.drop_dead_links(db, None, [j.url])
                db.commit()
            if d.get("description"):
                j.description = d["description"]
                db.commit()
        except Exception:
            db.rollback()
    return {
        "id": j.id,
        "title": j.title,
        "description": j.description or "",
        "job_type": j.job_type,
        "location": j.location,
        "url": j.url,
        "company": j.company.name,
        "cdesc": j.company.description,
    }


_PREVIEW_CACHE: dict[str, dict] = {}


def _key(req: CvReq):
    if not req.ai:
        return None
    if not settings.anthropic_api_key:
        raise AppError(400, "AI polish is not enabled on this server")
    return settings.anthropic_api_key


def parse(body: dict):
    if body.get("latex"):
        src = str(body["latex"])[:200000]
        if not latexcv.is_safe(src):
            raise AppError(400, "LaTeX contains disallowed commands")
        return {"cv": latexcv.parse_latex(src), "latex": src, "source": "latex"}
    c = cvmod.parse_cv(str(body.get("text", ""))[:60000])
    return {"cv": c, "latex": latexcv.to_latex(c), "source": "text"}


def letter_pdf(req: LetterPdfReq, db: Session):
    if not latexcv.compiler():
        raise AppError(503, "building a letter PDF needs a LaTeX compiler on this server")
    job = _job(db, req.job_id) if req.job_id else None
    src = latexcv.letter_latex(req.text, req.cv, job, req.paper)[:200000]
    if not latexcv.is_safe(src):
        raise AppError(400, "LaTeX contains disallowed commands")
    pdf, err = latexcv.compile_pdf(src)
    if not pdf:
        raise AppError(422, {"error": err or "compilation failed"})
    return {"pdf_b64": base64.b64encode(pdf).decode(), "engine": "local", "bytes": len(pdf)}


def ai_tailor(req: AiReq, db: Session):
    if not settings.anthropic_api_key:
        raise AppError(400, "AI tailoring is not enabled on this server (set ANTHROPIC_API_KEY)")
    if not req.consent:
        raise AppError(400, "AI tailoring sends your CV to Anthropic; consent=true is required")
    j = _job(db, req.job_id)
    try:
        r = cvmod.ai_tailor(req.cv, j, settings.anthropic_api_key)
    except Exception as e:
        raise AppError(502, f"AI tailoring failed: {str(e)[:120]}") from e
    r["latex"] = latexcv.to_latex(r["cv"])
    r["job"] = {"title": j["title"], "company": j["company"]}
    return r


def cv_gaps(req: GapsReq, db: Session):
    return gaps.analyse(req.cv, req.target, _job(db, req.job_id) if req.job_id else None)


def compilers():
    return {
        "local": bool(latexcv.compiler()),
        "local_name": (latexcv.compiler() or "").split("/")[-1],
        "public": list(latexcv.PUBLIC_SERVICES),
        "ai": bool(settings.anthropic_api_key),
    }


def pdf(req: PdfReq):
    src = (req.latex or (latexcv.to_latex(req.cv) if req.cv else ""))[:200000]
    if not src.strip():
        raise AppError(400, "nothing to compile")
    if not latexcv.is_safe(src):
        raise AppError(400, "LaTeX contains disallowed commands")
    mode = req.mode if req.mode in ("local", "public", "auto") else "auto"
    if mode == "public" and not req.allow_public:
        raise AppError(400, "sending the CV to a public LaTeX service needs allow_public=true")
    r = latexcv.compile_any(src, mode)
    if not r["pdf"]:
        raise AppError(
            422, {"error": r["error"] or "compilation failed", "local_available": r["local_available"], "latex": src}
        )
    return {"pdf_b64": base64.b64encode(r["pdf"]).decode(), "engine": r["engine"], "bytes": len(r["pdf"])}


def latex(body: dict):
    return {"latex": latexcv.render(body.get("cv") or {}, body.get("template", "classic"), body.get("paper", "a4"))}


def templates():
    return {
        "templates": [
            {"id": "mine", "label": "My CV"},
            {"id": "classic", "label": "Classic"},
            {"id": "compact", "label": "Compact"},
            {"id": "modern", "label": "Modern"},
        ],
        "papers": list(latexcv.PAPERS),
    }


def rx_export(body: dict):
    from app.cvtools import rxresume

    return rxresume.to_rx(body.get("cv") or {}, body.get("template", "classic"), body.get("paper", "a4"))


def tailor(req: CvReq, db: Session):
    key = _key(req)
    j = _job(db, req.job_id)
    t = cvmod.tailor(req.cv, j, j["company"])
    text = cvmod.render_text(t["cv"])
    if key:
        try:
            text = cvmod.polish("CV (plain text)", cvmod.render_text(req.cv), j, text, key)
        except Exception as e:
            raise AppError(502, f"AI polish failed: {str(e)[:100]}") from e
    t.update(text=text, html=cvmod.render_html(t["cv"]), ai=bool(key))
    src = req.latex[:200000]
    if src:
        if not latexcv.is_safe(src):
            raise AppError(400, "LaTeX contains disallowed commands")
        t["latex"], t["changes"] = latexcv.tailor_latex(src, t["keywords"], t["matched"])
        if req.compile:
            pdf, err = latexcv.compile_pdf(t["latex"])
            t["pdf_b64"] = base64.b64encode(pdf).decode() if pdf else None
            t["pdf_error"] = err
    return t


def cover(req: CvReq, db: Session):
    key = _key(req)
    j = _job(db, req.job_id)
    out = cvmod.cover_letter(req.cv, j, {"name": j["company"], "description": j["cdesc"]}, req.tone, req.extra)
    if key:
        try:
            out["text"] = cvmod.polish("cover letter", cvmod.render_text(req.cv), j, out["text"], key)
        except Exception as e:
            raise AppError(502, f"AI polish failed: {str(e)[:100]}") from e
    out.update(ai=bool(key), job={"title": j["title"], "company": j["company"], "url": j["url"]})
    return out


def import_file(data: bytes, filename: str):
    if not data:
        raise AppError(400, "empty file")
    try:
        return cvmod.import_cv(data, filename)
    except Exception as e:
        raise AppError(400, f"could not read the file: {str(e)[:140]}") from e


def import_text(data: bytes, filename: str):
    if not data:
        raise AppError(400, "empty file")
    try:
        text = cvmod.clean_letter(cvmod.extract_text(data, filename)).strip()
    except Exception as e:
        raise AppError(400, f"could not read the file: {str(e)[:140]}") from e
    if not text:
        raise AppError(400, "no text found in the file (a scanned image PDF cannot be read)")
    return {"text": text[:8000]}


def preview(req: PreviewReq):
    if not latexcv.compiler():
        raise AppError(503, "live preview needs a LaTeX compiler on this server")
    src = latexcv.render(req.cv, req.template, req.paper)[:200000]
    if not latexcv.is_safe(src):
        raise AppError(400, "LaTeX contains disallowed commands")
    import hashlib

    key = hashlib.sha256(src.encode()).hexdigest()
    if key in _PREVIEW_CACHE:
        return _PREVIEW_CACHE[key]
    pdf, err = latexcv.compile_pdf(src)
    if not pdf:
        raise AppError(422, {"error": err or "compilation failed"})
    out = {"pdf_b64": base64.b64encode(pdf).decode(), "engine": "local", "bytes": len(pdf), "cached": False}
    if len(_PREVIEW_CACHE) > 40:
        _PREVIEW_CACHE.pop(next(iter(_PREVIEW_CACHE)))
    _PREVIEW_CACHE[key] = {**out, "cached": True}
    return out
