"""Request bodies of /assistant."""

from pydantic import BaseModel, Field

from app.services import assistant_service as sv


class AskIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=sv.MAX_MESSAGE)
    consent: bool = False
    cv: bool = True
    notes: bool = True
    emails: bool = True
