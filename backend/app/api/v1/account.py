"""Your data and your sessions: export everything we hold, delete the account, see and end signed-in devices."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.account import DeleteIn
from app.schemas.responses import AccountExport, DeviceSession, doc
from app.usecases import account as uc

router = APIRouter(prefix="/me", tags=["account"])


@router.get(
    "/export",
    summary="Download everything we store about you as JSON (no passwords, tokens or API keys)",
    responses=doc(AccountExport),
)
def export(response: Response, db: Session = Depends(get_db), user: User = Depends(current_user)):
    response.headers["Content-Disposition"] = 'attachment; filename="career-tracker-export.json"'
    return uc.export(db=db, user=user)


@router.post(
    "/account/delete", status_code=204, summary="Permanently delete your account and everything attached to it"
)
def delete_account(
    body: DeleteIn, response: Response, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    uc.delete_account(body=body, db=db, user=user)
    response.delete_cookie("refresh_token", path="/api/v1/auth")


@router.get("/sessions", summary="Signed-in devices (active refresh tokens)", responses=doc(list[DeviceSession]))
def sessions(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.sessions(db=db, user=user)


@router.delete("/sessions/{family}", status_code=204)
def end_session(family: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.end_session(family=family, db=db, user=user)


@router.delete("/sessions", status_code=204, summary="Sign out everywhere")
def end_all(response: Response, db: Session = Depends(get_db), user: User = Depends(current_user)):
    uc.end_all(db=db, user=user)
    response.delete_cookie("refresh_token", path="/api/v1/auth")
