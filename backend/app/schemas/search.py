"""The parameters of a job search."""
from typing import Literal

from pydantic import BaseModel, Field


Sort = Literal["relevance", "newest", "oldest", "salary", "fit", "ai_fit", "best"]
Mode = Literal["hybrid", "exact", "keyword", "semantic"]   # smart | exact words (LinkedIn-style) | related words (synonyms) | by meaning


class SearchParams(BaseModel):
    q: str = ""
    mode: Mode = "hybrid"
    sort: Sort | None = None                       # default: relevance when q is given, else newest
    category: str | None = None                     # legacy: tech | other (use `sector`)
    scope: Literal["mine", "all"] = "all"          # mine: the signed-in user's profile fills every filter left empty (sector, country, cities, level...)
    sector: list[str] = []                          # tech | architecture | engineering | design | finance | ... (GET /meta/sectors)
    country: list[str] = []                         # ISO codes: NL, BE, DE, AE ... (a job in several countries matches any of them)
    region: list[str] = []                          # benelux | dach | nordics | uk_ie | south | cee | eu | europe | gcc | middle_east | mena | africa | emea
    work_mode: list[str] = []                       # onsite | hybrid | remote
    remote_open: bool = True                        # with a country/region filter: also show remote jobs open to it ("Remote - Europe", "Anywhere")
    kind: Literal["job", "internship"] | None = None
    job_type: list[str] = []                        # internship | traineeship | junior | job | senior
    domain: list[str] = []                          # mobile | backend | frontend | fullstack | software | data | devops | security | qa | embedded | design | product | other
    language: list[str] = []                        # english_ok | dutch_plus | dutch_required
    city: list[str] = []
    near_cities: list[str] = []                     # set from the profile: these cities OR remote (an explicit `city` filter wins)
    location: str | None = None
    near: str | None = None                        # radius search: a Dutch city ...
    radius_km: int | None = Field(None, ge=1, le=200)   # ... and how far around it
    remote: bool | None = None
    sponsor: bool | None = None                     # only companies on the IND recognised-sponsor register (flag, not a default filter)
    skills: list[str] = []
    skills_mode: Literal["any", "all"] = "any"
    company_id: int | None = None
    min_salary: float | None = None                 # monthly gross EUR (yearly values are divided by 12)
    days: int | None = Field(None, ge=1, le=365)    # posted within the last N days
    status: str = "open"
    page: int = Field(1, ge=1)
    limit: int = Field(20, ge=1, le=100)
