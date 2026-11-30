"""Request bodies of /docs."""

from pydantic import BaseModel, Field


class DocIn(BaseModel):
    kind: str
    name: str = Field("", max_length=120)
    data: dict
    job_id: int | None = None
    make_default: bool = False
    folder: str | None = Field(None, max_length=60)


class DocPatch(BaseModel):
    name: str | None = Field(None, max_length=120)
    data: dict | None = None
    job_id: int | None = None
    folder: str | None = Field(None, max_length=60)
