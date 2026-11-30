"""Request bodies of /cv."""
from pydantic import BaseModel, Field


class CvReq(BaseModel):
    cv: dict
    job_id: int
    tone: str = "professional"
    extra: str = ""
    ai: bool = False
    latex: str = ""
    compile: bool = False


class LetterPdfReq(BaseModel):
    text: str = Field(..., min_length=1, max_length=8000)
    cv: dict
    job_id: int | None = None
    paper: str = "a4"


class PdfReq(BaseModel):
    latex: str = ""
    cv: dict | None = None
    mode: str = "auto"            # local | public | auto
    allow_public: bool = False    # explicit consent: the document is sent to a third-party LaTeX service


class AiReq(BaseModel):
    cv: dict
    job_id: int
    consent: bool = False         # explicit: the CV and the posting are sent to Anthropic


class GapsReq(BaseModel):
    cv: dict
    target: str = ""              # mobile | software | internship (ignored when job_id is given)
    job_id: int | None = None


class PreviewReq(BaseModel):
    cv: dict
    template: str = "classic"
    paper: str = "a4"
