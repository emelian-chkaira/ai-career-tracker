"""Which version is running, and what changed in each."""

from fastapi import APIRouter

from app.schemas.responses import VersionOut, doc
from app.usecases import about as uc

router = APIRouter(tags=["about"])


@router.get("/version", summary="The running version and the changelog (public)", responses=doc(VersionOut))
def version():
    return uc.version()
