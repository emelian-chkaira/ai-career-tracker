"""Send one e-mail, or save it as a Gmail draft, from the user's connected Gmail. The gmail.modify permission the app already asks
for covers messages.send and drafts.create, so no new Google consent is needed."""

import base64
from email.message import EmailMessage
from email.utils import formataddr

import httpx

from app.services import gmail_service as gm
from app.services.mail_service import MailError


def _post(path: str, token: str, body: dict) -> dict:
    try:
        r = httpx.post(gm.API + path, json=body, headers={"Authorization": f"Bearer {token}"}, timeout=60)
    except httpx.HTTPError as e:
        raise MailError(f"cannot reach Gmail ({str(e)[:60]})") from e
    if r.status_code == 403 and ("insufficient" in r.text.lower() or "scope" in r.text.lower()):
        raise MailError(
            "Gmail did not give this app permission to send. Press Reconnect in the Inbox and accept every permission."
        )
    if r.status_code not in (200, 201):
        raise MailError(f"Gmail error {r.status_code}: {r.text[:160]}")
    return r.json()


def build(
    sender: str,
    sender_name: str,
    to: str,
    subject: str,
    body: str,
    attachment: tuple[str, bytes] | None = None,
    in_reply_to: str | None = None,
) -> EmailMessage:
    m = EmailMessage()
    m["From"] = formataddr((sender_name, sender)) if sender_name else sender
    m["To"] = to
    m["Subject"] = subject
    if in_reply_to:
        m["In-Reply-To"] = in_reply_to
        m["References"] = in_reply_to
    m.set_content(body)
    if attachment:
        name, data = attachment
        m.add_attachment(data, maintype="application", subtype="pdf", filename=name)
    return m


def _raw(m: EmailMessage) -> str:
    return base64.urlsafe_b64encode(m.as_bytes()).decode()


def send(refresh_token: str, m: EmailMessage, thread_id: str | None = None) -> dict:
    """-> {id, threadId, message_id_header}"""
    tok = gm.access_token(refresh_token)
    body = {"raw": _raw(m), **({"threadId": thread_id} if thread_id else {})}
    r = _post("/messages/send", tok, body)
    return {"id": r.get("id"), "threadId": r.get("threadId"), "header_id": _header_id(tok, r.get("id"))}


def draft(refresh_token: str, m: EmailMessage, thread_id: str | None = None) -> dict:
    tok = gm.access_token(refresh_token)
    msg = {"raw": _raw(m), **({"threadId": thread_id} if thread_id else {})}
    r = _post("/drafts", tok, {"message": msg})
    return {
        "draft_id": r.get("id"),
        "id": (r.get("message") or {}).get("id"),
        "threadId": (r.get("message") or {}).get("threadId"),
    }


def _header_id(tok: str, gmail_id: str | None) -> str | None:
    """The Message-ID header Gmail gave the sent mail, so a follow-up can reply in the same thread."""
    if not gmail_id:
        return None
    try:
        m = gm._get(f"/messages/{gmail_id}", tok, format="metadata", metadataHeaders=["Message-ID"])
        return next(
            (h["value"] for h in m.get("payload", {}).get("headers", []) if h["name"].lower() == "message-id"), None
        )
    except MailError:
        return None


def thread_state(refresh_token: str, thread_id: str, own_address: str) -> dict:
    """Did anyone answer? Counts the thread's messages that were not sent by the user. Draft-only threads count nothing."""
    tok = gm.access_token(refresh_token)
    t = gm._get(f"/threads/{thread_id}", tok, format="metadata", metadataHeaders=["From"])
    replies = 0
    for m in t.get("messages", []):
        frm = next((h["value"] for h in m.get("payload", {}).get("headers", []) if h["name"].lower() == "from"), "")
        if own_address.lower() not in frm.lower() and "DRAFT" not in m.get("labelIds", []):
            replies += 1
    return {"messages": len(t.get("messages", [])), "replies": replies}
