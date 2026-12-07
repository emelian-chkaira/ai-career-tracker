"""Outreach: find the addresses companies publish for applicants and write to them from your own Gmail."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.outreach import (
    AdvertRunIn,
    CampaignRunIn,
    ContactIn,
    DraftIn,
    FindIn,
    HunterRunIn,
    ListRowIn,
    OutreachFilters,
    OutreachSettingsIn,
    SearchRunIn,
    SendIn,
    TemplateIn,
    WebRunIn,
)
from app.schemas.responses import Ok, doc
from app.schemas.responses_outreach import (
    AdvertOptions,
    CampaignList,
    CampaignOptions,
    Contacts,
    CvStored,
    DraftOut,
    MatchCount,
    OutreachCompany,
    OutreachCompanyRow,
    OutreachMessage,
    OutreachStatus,
    OutreachTask,
    OutreachTaskState,
    Preview,
    RepliesChecked,
    ServiceAccount,
    TemplateSaved,
)
from app.usecases import outreach as uc
from app.usecases import outreach_campaign as camp

router = APIRouter(prefix="/outreach", tags=["outreach"])


@router.get("/status", responses=doc(OutreachStatus))
def status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.status(db=db, user=user)


@router.put("/settings", summary="Daily limit, signature and the keys of the lookup services", responses=doc(Ok))
def put_settings(body: OutreachSettingsIn, user: User = Depends(current_user)):
    return uc.put_settings(body=body, user=user)


@router.put("/cv", summary="The CV PDF to attach (raw body, 5 MB at most)", responses=doc(CvStored))
async def put_cv(request: Request, name: str = "CV.pdf", user: User = Depends(current_user)):
    return uc.put_cv(data=await request.body(), name=name, user=user)


@router.delete("/cv", status_code=204)
def delete_cv(user: User = Depends(current_user)):
    uc.delete_cv(user=user)


@router.get("/companies", responses=doc(list[OutreachCompanyRow]))
def companies(q: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.companies(q=q, db=db, user=user)


@router.get("/companies/{cid}", responses=doc(OutreachCompany))
def company(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.company(cid=cid, db=db, user=user)


@router.post("/companies/{cid}/find", summary="Look up the addresses of one company", responses=doc(Contacts))
def find(cid: int, body: FindIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.find(cid=cid, body=body, db=db, user=user)


@router.post("/companies/{cid}/contacts", summary="Add an address you found yourself", responses=doc(Contacts))
def add_contact(cid: int, body: ContactIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.add_contact(cid=cid, body=body, db=db, user=user)


@router.post("/draft", summary="Write an e-mail or a follow-up from your CV", responses=doc(DraftOut))
def draft(body: DraftIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.draft(body=body, db=db, user=user)


@router.post("/send", summary="Send one e-mail, or save it as a Gmail draft", responses=doc(OutreachMessage))
def send(body: SendIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.send(body=body, db=db, user=user)


@router.get("/messages", responses=doc(list[OutreachMessage]))
def messages(user: User = Depends(current_user)):
    return uc.messages(user=user)


@router.delete("/messages/{message_id}", status_code=204)
def forget(message_id: str, user: User = Depends(current_user)):
    uc.forget(message_id=message_id, user=user)


@router.post("/check-replies", responses=doc(RepliesChecked))
def check_replies(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.check_replies(db=db, user=user)


# ------------------------------------------------------------------ many companies at once
@router.get("/campaign/options", responses=doc(CampaignOptions))
def options(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.options(db=db, user=user)


@router.post("/campaign/match", summary="How many companies match these filters", responses=doc(MatchCount))
def match(body: OutreachFilters, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.match(f=body, db=db, user=user)


@router.post(
    "/campaign/search", summary="List the next companies and find their addresses", responses=doc(OutreachTask)
)
def search(body: SearchRunIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.search(body=body, db=db, user=user)


@router.get("/campaign/task", responses=doc(OutreachTaskState))
def task_state(user: User = Depends(current_user)):
    return camp.task_state(user=user)


@router.post("/campaign/task/stop", responses=doc(Ok))
def task_stop(user: User = Depends(current_user)):
    return camp.task_stop(user=user)


@router.get("/campaign/list", responses=doc(CampaignList))
def get_list(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.get_list(db=db, user=user)


@router.put("/campaign/list/{cid}", summary="Choose the address, or tick a company in or out", responses=doc(Ok))
def put_row(cid: int, body: ListRowIn, user: User = Depends(current_user)):
    return camp.put_row(cid=cid, body=body, user=user)


@router.delete("/campaign/list", summary="Empty the list", responses=doc(Ok))
def clear_list(only_empty: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.clear_list(only_empty=only_empty, db=db, user=user)


@router.get("/campaign/adverts", responses=doc(AdvertOptions))
def advert_options(country: str = "NL", user: User = Depends(current_user)):
    return camp.advert_options(country=country, user=user)


@router.post("/campaign/adverts", summary="Collect addresses printed in job adverts", responses=doc(OutreachTask))
def advert_run(body: AdvertRunIn, user: User = Depends(current_user)):
    return camp.advert_run(body=body, user=user)


@router.get("/campaign/check", responses=doc(ServiceAccount))
def check_account(user: User = Depends(current_user)):
    return camp.account("zerobounce", user)


@router.post("/campaign/check", summary="Check that the picked addresses exist", responses=doc(OutreachTask))
def check_run(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.check_run(db=db, user=user)


@router.get("/campaign/web", responses=doc(ServiceAccount))
def web_account(user: User = Depends(current_user)):
    return camp.account("tavily", user)


@router.post("/campaign/web", summary="Search the web for the missing addresses", responses=doc(OutreachTask))
def web_run(body: WebRunIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.web_run(body=body, db=db, user=user)


@router.get("/campaign/hunter", responses=doc(ServiceAccount))
def hunter_account(user: User = Depends(current_user)):
    return camp.account("hunter", user)


@router.post("/campaign/hunter", summary="Ask Hunter.io about the missing addresses", responses=doc(OutreachTask))
def hunter_run(body: HunterRunIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.hunter_run(body=body, db=db, user=user)


@router.put("/campaign/template", responses=doc(TemplateSaved))
def put_template(body: TemplateIn, user: User = Depends(current_user)):
    return camp.put_template(body=body, user=user)


@router.get("/campaign/preview/{cid}", responses=doc(Preview))
def preview(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.preview(cid=cid, db=db, user=user)


@router.post("/campaign/run", summary="Send, or save as drafts, to the ticked companies", responses=doc(OutreachTask))
def run(body: CampaignRunIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return camp.run(body=body, db=db, user=user)
