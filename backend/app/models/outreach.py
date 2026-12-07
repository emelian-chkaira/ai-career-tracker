import datetime as dt
import uuid

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class UserOutreach(Base):
    """Everything Outreach keeps for one user: the company list, addresses found, e-mails written, the template and the
    (encrypted) keys of the optional lookup services in `data`; and the CV PDF to attach."""

    __tablename__ = "user_outreach"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    data: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    cv_name: Mapped[str | None] = mapped_column(String(100))
    cv_pdf: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
