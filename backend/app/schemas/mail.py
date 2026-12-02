"""Request bodies of /mail."""

from pydantic import BaseModel, Field


# ------------------------------------------------------------------ AI settings
class AiIn(BaseModel):
    provider: str
    model: str | None = Field(None, max_length=120)
    base_url: str | None = Field(None, max_length=300)
    api_key: str | None = Field(None, max_length=400)  # omitted/None keeps the saved key; "" removes it
    task_models: dict[str, str] | None = None  # {"scoring": "model", ...}; omitted keeps, {} clears
    style: dict | None = None  # {tone, formality, language, avoid: [...], instructions}


# ------------------------------------------------------------------ sync / import
class SyncIn(BaseModel):
    account_id: int
    days: int | None = Field(None, ge=1, le=365)
    consent: bool = False
    auto_apply: bool = False  # move the pipeline automatically for very confident matches (undoable)
    auto_archive: bool = False  # and archive those e-mails in Gmail


class EventPatch(BaseModel):
    category: str | None = None
    company: str | None = Field(None, max_length=200)
    role: str | None = Field(None, max_length=250)
    job_id: int | None = None
    unlink_job: bool = False


class Bulk(BaseModel):
    ids: list[int] = Field(max_length=500)
    action: str  # accept | dismiss | delete | archive
