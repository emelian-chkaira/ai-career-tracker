"""Request bodies of /cv_tailor."""

from pydantic import BaseModel


class RunIn(BaseModel):
    consent: bool = False
    tone: str = "professional"
    extra: str = ""


class FieldIn(BaseModel):
    text: str
    instruction: str = ""
    kind: str = "bullet"
    consent: bool = False


class AutoIn(BaseModel):
    on: bool = False
    stages: list[str] = ["shortlisted"]
    push_rr: bool = True
    consent: bool = False


class RebuildIn(RunIn):
    push: bool = True


class EditIn(BaseModel):
    cv: dict | None = None
    template: str | None = None
    paper: str | None = None
    cover_letter: str | None = None


class PdfIn(BaseModel):
    mode: str = "auto"
    allow_public: bool = False
