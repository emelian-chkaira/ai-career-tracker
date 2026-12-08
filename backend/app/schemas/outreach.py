"""What Outreach accepts."""

from typing import Literal

from pydantic import BaseModel, Field


class OutreachSettingsIn(BaseModel):
    daily_cap: int | None = Field(None, ge=1, le=100)
    signature: str | None = Field(None, max_length=600)
    hunter_key: str | None = Field(None, max_length=120)  # "" removes it
    tavily_key: str | None = Field(None, max_length=120)  # "" removes it
    zerobounce_key: str | None = Field(None, max_length=120)  # "" removes it


class FindIn(BaseModel):
    hunter: bool = False


class ContactIn(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field("", max_length=120)
    note: str = Field("", max_length=200)


class DraftIn(BaseModel):
    company_id: int
    job_id: int | None = None
    to_name: str = Field("", max_length=120)
    notes: str = Field("", max_length=800)
    language: str = Field("English", max_length=30)
    consent: bool = False
    follow_up_of: str | None = None


class SendIn(BaseModel):
    company_id: int
    job_id: int | None = None
    to: str = Field(max_length=200)
    to_name: str = Field("", max_length=120)
    subject: str = Field(min_length=3, max_length=150)
    body: str = Field(min_length=40, max_length=6000)
    attach_cv: bool = True
    mode: Literal["send", "draft"] = "send"
    follow_up_of: str | None = None
    force: bool = False  # send even though this address got an e-mail in the last 30 days


MAX_LIST = 2000  # companies one campaign list holds, so also the most one search takes


class OutreachFilters(BaseModel):
    countries: list[str] = Field(default_factory=list, max_length=80)  # ISO codes; empty = anywhere
    city: str = Field("", max_length=200)  # one or several, separated by commas
    domain: str = Field("", max_length=16)
    keyword: str = Field("", max_length=60)
    source: Literal["all", "following", "pipeline"] = "all"
    sectors: list[str] = Field(default_factory=list, max_length=6)
    sponsors_only: bool = False
    tech_only: bool = False
    internships_only: bool = False
    skip_contacted: bool = True


class SearchRunIn(OutreachFilters):
    limit: int = Field(30, ge=1, le=MAX_LIST)


class HunterRunIn(BaseModel):
    limit: int = Field(10, ge=1, le=50)  # companies to ask about: one Hunter search each


class WebRunIn(BaseModel):
    limit: int = Field(50, ge=1, le=500)  # companies to search: one credit each


class AdvertRunIn(BaseModel):
    country: str = Field(pattern="^[A-Z]{2}$")
    city: str = Field("", max_length=60)
    words: list[str] = Field(min_length=1, max_length=8)
    per_word: int = Field(50, ge=10, le=100)


class ListRowIn(BaseModel):
    to: str | None = Field(None, max_length=200)
    included: bool | None = None


class TemplateIn(BaseModel):
    subject: str = Field(min_length=3, max_length=150)
    body: str = Field(min_length=40, max_length=5000)


class CampaignRunIn(BaseModel):
    mode: Literal["send", "draft"]
    company_ids: list[int] = Field(min_length=1, max_length=MAX_LIST)  # exactly the rows shown as ticked
    attach_cv: bool = True
