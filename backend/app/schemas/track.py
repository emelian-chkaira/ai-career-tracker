"""Request bodies of /track."""

import datetime as dt

from pydantic import BaseModel, Field


class TrackIn(BaseModel):
    notes: str | None = Field(None, max_length=8000)
    applied_at: dt.datetime | None = None
    follow_up_at: dt.datetime | None = None
    clear_follow_up: bool = False
    follow_up_note: str | None = Field(None, max_length=200)
    contact: str | None = Field(None, max_length=200)
    offer_details: str | None = Field(None, max_length=200)


class EventIn(BaseModel):
    kind: str = "note"
    title: str = Field(..., min_length=1, max_length=200)
    body: str | None = Field(None, max_length=4000)
    at: dt.datetime | None = None


# ------------------------------------------------------------------ tasks per job
class TaskIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    due_at: dt.datetime | None = None


class TaskPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    due_at: dt.datetime | None = None
    done: bool | None = None
