"""CV tools — stateless: nothing is stored server-side; the client keeps the CV and sends it with each request."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core import ratelimit
from app.core.db import get_db
from app.core.deps import client_ip
from app.schemas.cv import AiReq, CvReq, GapsReq, LetterPdfReq, PdfReq, PreviewReq
from app.schemas.responses import (
    AiTailored,
    Compilers,
    CoverDraft,
    GapsOut,
    ImportedCv,
    LatexOut,
    ParsedCv,
    PdfOut,
    PreviewPdf,
    TailorPreview,
    Templates,
    TextOut,
    doc,
)
from app.usecases import cv as uc

router = APIRouter(prefix="/cv", tags=["cv"])


def guard(request: Request):
    if not ratelimit.allow("cv:" + client_ip(request), 30):
        raise HTTPException(429, "too many CV requests, try again in a minute")


@router.post(
    "/extract",
    dependencies=[Depends(guard)],
    summary="PDF/DOCX/text/LaTeX -> structured CV + LaTeX source",
    responses=doc(ImportedCv),
)
async def extract(request: Request, filename: str = ""):
    return uc.import_file(await request.body(), filename)


@router.post(
    "/extract-text",
    dependencies=[Depends(guard)],
    summary="PDF/DOCX/text -> plain text (to import a cover letter)",
    responses=doc(TextOut),
)
async def extract_text(request: Request, filename: str = ""):
    return uc.import_text(await request.body(), filename)


@router.post("/parse", dependencies=[Depends(guard)], responses=doc(ParsedCv))
def parse(body: dict):
    return uc.parse(body=body)


@router.post(
    "/letter-pdf",
    dependencies=[Depends(guard)],
    summary="A cover letter as a PDF in the same look as the CV (local compiler only)",
    responses=doc(PdfOut),
)
def letter_pdf(req: LetterPdfReq, db: Session = Depends(get_db)):
    return uc.letter_pdf(req=req, db=db)


@router.post(
    "/ai-tailor",
    dependencies=[Depends(guard)],
    summary="LLM rewrite of the CV for one job (opt-in, no invented facts)",
    responses=doc(AiTailored),
)
def ai_tailor(req: AiReq, db: Session = Depends(get_db)):
    return uc.ai_tailor(req=req, db=db)


@router.post(
    "/gaps",
    dependencies=[Depends(guard)],
    summary="What the CV is missing for a target role or one job: pre-filled, editable proposals (nothing is applied)",
    responses=doc(GapsOut),
)
def cv_gaps(req: GapsReq, db: Session = Depends(get_db)):
    return uc.cv_gaps(req=req, db=db)


@router.get("/compilers", summary="Which LaTeX compilers can build a PDF", responses=doc(Compilers))
def compilers():
    return uc.compilers()


@router.post(
    "/pdf",
    dependencies=[Depends(guard)],
    summary="LaTeX (or structured CV) -> PDF, locally or via a public LaTeX service (opt-in)",
    responses=doc(PdfOut),
)
def pdf(req: PdfReq):
    return uc.pdf(req=req)


@router.post("/latex", dependencies=[Depends(guard)], responses=doc(LatexOut))
def latex(body: dict):
    return uc.latex(body=body)


@router.get("/templates", summary="Available layouts and paper sizes", responses=doc(Templates))
def templates():
    return uc.templates()


@router.post(
    "/rx/export", dependencies=[Depends(guard)], summary="Export the CV as Reactive Resume v5 JSON", responses=doc(dict)
)
def rx_export(body: dict):
    return uc.rx_export(body=body)


@router.post(
    "/preview",
    summary="Live preview: build the PDF with the local compiler only (never a third-party service)",
    responses=doc(PreviewPdf),
)
def preview(req: PreviewReq, request: Request):
    if not ratelimit.allow("cvprev:" + client_ip(request), 120):
        raise HTTPException(429, "too many previews, slow down for a moment")
    return uc.preview(req=req)


@router.post("/tailor", dependencies=[Depends(guard)], responses=doc(TailorPreview))
def tailor(req: CvReq, db: Session = Depends(get_db)):
    return uc.tailor(req=req, db=db)


@router.post("/cover-letter", dependencies=[Depends(guard)], responses=doc(CoverDraft))
def cover(req: CvReq, db: Session = Depends(get_db)):
    return uc.cover(req=req, db=db)
