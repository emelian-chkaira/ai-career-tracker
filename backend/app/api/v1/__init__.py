from fastapi import APIRouter

from . import (
    about,
    account,
    admin,
    analytics,
    assistant,
    auth,
    companies,
    cv,
    cv_chat,
    cv_coach,
    cv_tailor,
    docs,
    fit,
    jobs,
    mail,
    me,
    outreach,
    rr,
    tasks,
    track,
)

api = APIRouter(prefix="/api/v1")
for m in (
    auth,
    jobs,
    companies,
    me,
    analytics,
    cv,
    admin,
    tasks,
    mail,
    fit,
    track,
    cv_tailor,
    assistant,
    account,
    rr,
    cv_coach,
    docs,
    cv_chat,
    about,
    outreach,
):
    api.include_router(m.router)
api.include_router(mail.ai)
