"""AI settings, the connected Gmail account (Google OAuth) and the extracted job e-mails (accept / dismiss / edit) of the signed-in user."""

from fastapi import APIRouter, Depends, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.mail import AiIn, Bulk, EventPatch, SyncIn
from app.schemas.responses import (
    AiProvider,
    AiSettings,
    AiTest,
    Changed,
    GmailStatus,
    MailAccountOut,
    MailboxTest,
    MailEventsOut,
    MailMessage,
    Ok,
    OkStage,
    Progress,
    SyncRun,
    TaskRef,
    UrlOut,
    doc,
)
from app.usecases import mail as uc

router = APIRouter(prefix="/mail", tags=["mail"])
ai = APIRouter(prefix="/ai", tags=["ai"])


@ai.get(
    "/providers",
    summary="Every provider preset (editable defaults): local Ollama, free tiers, Chinese models, Claude, OpenAI-compatible…",
    responses=doc(list[AiProvider]),
)
def providers():
    return uc.providers()


@ai.get("/settings", responses=doc(AiSettings))
def get_ai(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.get_ai(user=user, db=db)


@ai.put("/settings", responses=doc(AiSettings))
def put_ai(body: AiIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.put_ai(body=body, user=user, db=db)


@ai.post("/test", summary="Check that the saved provider, model and key work", responses=doc(AiTest))
def test_ai(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.test_ai(user=user, db=db)


@router.get("/accounts", responses=doc(list[MailAccountOut]))
def accounts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.accounts(user=user, db=db)


@router.delete(
    "/accounts/{aid}",
    status_code=204,
    summary="Disconnect: deletes the saved Google token (extracted events stay until you delete them)",
)
def del_account(aid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.del_account(aid=aid, user=user, db=db)


@router.post("/accounts/{aid}/test", responses=doc(MailboxTest))
def test_account(aid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.test_account(aid=aid, user=user, db=db)


@router.get("/gmail/status", responses=doc(GmailStatus))
def gmail_status():
    return uc.gmail_status()


@router.post(
    "/gmail/start",
    summary="URL of Google's consent screen; the browser goes there and comes back to /gmail/callback",
    responses=doc(UrlOut),
)
def gmail_start(user: User = Depends(current_user)):
    return uc.gmail_start(user=user)


@router.get("/gmail/callback", include_in_schema=False)
def gmail_callback(code: str = "", state: str = "", error: str = "", db: Session = Depends(get_db)):
    back = settings.api_url.rstrip("/") + "/inbox"
    if error or not code:
        return RedirectResponse(f"{back}?gmail=denied")
    return RedirectResponse(f"{back}?{uc.gmail_connect(code=code, state=state, db=db)}")


@router.post(
    "/sync",
    status_code=202,
    summary="Read the mailbox in the background and extract job e-mails",
    responses=doc(TaskRef, 202),
)
def sync(body: SyncIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.sync(body=body, user=user, db=db)


@router.get(
    "/sync-history",
    summary="The last mailbox syncs: when, how many e-mails, what was found, what failed",
    responses=doc(list[SyncRun]),
)
def sync_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.sync_history(user=user, db=db)


@router.get("/sync/{tid}", responses=doc(Progress))
def sync_status(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.sync_status(tid=tid, user=user, db=db)


@router.get("/events", responses=doc(MailEventsOut))
def events(
    status: str | None = None,
    category: str | None = None,
    q: str | None = None,
    job_id: int | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return uc.events(status=status, category=category, q=q, job_id=job_id, user=user, db=db)


@router.get(
    "/events/{eid}/message",
    summary="The e-mail itself, read live from Gmail (never stored)",
    responses=doc(MailMessage),
)
def event_message(eid: int, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    message = uc.event_message(eid=eid, user=user, db=db)
    response.headers["Cache-Control"] = "no-store"
    return message


@router.patch("/events/{eid}", summary="Correct what the classifier got wrong", responses=doc(Ok))
def patch_event(eid: int, body: EventPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.patch_event(eid=eid, body=body, user=user, db=db)


@router.post(
    "/events/{eid}/accept",
    summary="Keep it, and move the linked job in your pipeline (applied / interview / offer / rejected)",
    responses=doc(OkStage),
)
def accept(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.accept(eid=eid, user=user, db=db)


@router.post("/events/{eid}/undo", summary="Undo an automatic pipeline move", responses=doc(OkStage))
def undo(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.undo(eid=eid, user=user, db=db)


@router.post(
    "/events/{eid}/archive",
    summary="Archive this e-mail in Gmail: out of the inbox, labelled “Job search”, never deleted",
    responses=doc(Changed),
)
def archive(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.archive(eid=eid, user=user, db=db)


@router.post("/events/{eid}/dismiss", responses=doc(Ok))
def dismiss(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.dismiss(eid=eid, user=user, db=db)


@router.post("/events/bulk", responses=doc(Changed))
def bulk(body: Bulk, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.bulk(body=body, user=user, db=db)


@router.delete("/events", status_code=204, summary="Delete everything extracted from your e-mails")
def delete_events(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.delete_events(user=user, db=db)
