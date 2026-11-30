"""Request bodies of /cv_chat."""

from pydantic import BaseModel, Field


class ChatIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    target: str = Field("cv", pattern="^(cv|cover)$")
    cv: dict
    letter: str = Field("", max_length=8000)
    job_id: int | None = None
    history: list[dict] = Field(default_factory=list, max_length=20)
    consent: bool = False


class SuggestIn(BaseModel):
    cv: dict
