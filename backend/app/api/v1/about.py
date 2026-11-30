"""Which version is running, and what changed in each."""
from fastapi import APIRouter
from app.usecases import about as uc

router = APIRouter(tags=["about"])


@router.get("/version", summary="The running version and the changelog (public)")
def version():
    return uc.version()
