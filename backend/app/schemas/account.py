"""Request bodies of /account."""

from pydantic import BaseModel


class DeleteIn(BaseModel):
    confirm_email: str
