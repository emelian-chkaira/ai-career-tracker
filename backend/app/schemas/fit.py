"""Request bodies of /fit."""
from pydantic import BaseModel, Field


class CvIn(BaseModel):
    cv: dict


class DraftIn(BaseModel):
    draft: dict                       # {cv, latex, source, template, paper}


class ScoreOne(BaseModel):
    consent: bool = False
    force: bool = False
    cv_id: int | None = None      # a CV of the CV Studio library; none = the default one


class ScoreMany(BaseModel):
    job_ids: list[int] = Field(min_length=1, max_length=60)
    consent: bool = False
    cv_id: int | None = None
