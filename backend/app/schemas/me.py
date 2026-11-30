"""Request bodies of /me."""

from pydantic import BaseModel


# ---------- pipeline
class StageIn(BaseModel):
    stage: str | None = None
    notes: str | None = None


# ---------- saved searches / alerts
class SearchIn(BaseModel):
    name: str
    params: dict
    alert_frequency: str = "daily"
    channel_email: bool = True
