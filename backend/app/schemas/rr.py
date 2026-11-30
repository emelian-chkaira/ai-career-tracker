"""Request bodies of /rr."""

from pydantic import BaseModel, Field

from app.services import rr_service as rr


class ConnIn(BaseModel):
    base_url: str = Field(rr.HOSTED, max_length=300)
    api_key: str = Field(..., min_length=8, max_length=400)


class PushIn(BaseModel):
    cv: dict
    template: str = "classic"
    paper: str = "a4"
    name: str = Field("CV", max_length=80)
