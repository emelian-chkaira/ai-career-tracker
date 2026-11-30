"""Request bodies of /cv_coach."""

from pydantic import BaseModel, Field


class ChatIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    job_id: int | None = None
    history: list[dict] = Field(default_factory=list, max_length=20)
    consent: bool = False


class ApplyIn(BaseModel):
    proposals: list[dict] = Field(..., min_length=1, max_length=10)
