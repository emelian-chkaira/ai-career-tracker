"""Send one e-mail, or save it as a Gmail draft, from the user's connected Gmail. The gmail.modify permission the app already asks
for covers messages.send and drafts.create, so no new Google consent is needed."""

import base64
import datetime as dt
import re
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

import httpx

from app.services import gmail_service as gm
from app.services.mail_service import MailError

from .finder import base_domain

AUTO_SUBJECT = re.compile(
    r"\s*(automatic reply|automatische antwort|automatisch antwoord|auto[- ]?reply|out of (the )?office|abwesenheit"
    r"|risposta automatica|réponse automatique)",
    re.I,
)
NO_REPLY = re.compile(r"(no[-_.]?reply|do[-_.]?not[-_.]?reply)", re.I)
PUBLIC_MAIL = {
    "gmail.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "yahoo.com",
    "icloud.com",
    "proton.me",
    "ziggo.nl",
}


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


def answer_kind(headers: dict) -> str:
    """ "bounce" (not delivered), "auto" (out of office, no-reply systems) or "reply" (a person wrote)."""
    sender = parseaddr(headers.get("from", ""))[1].lower()
    if sender.startswith(("mailer-daemon@", "postmaster@")):
        return "bounce"
    if (
        headers.get("auto-submitted", "no").lower() != "no"
        or "x-autoreply" in headers
        or AUTO_SUBJECT.match(headers.get("subject", ""))
        or NO_REPLY.match(sender)
    ):
        return "auto"
    return "reply"


def sender_filter(address: str) -> str:
    """Whose later e-mails count as an answer: anyone at the company, or only that person on a public mail service."""
    domain = base_domain(address.rsplit("@", 1)[-1])
    return address if not domain or domain in PUBLIC_MAIL else domain


def answers(refresh_token: str, thread_id: str, to: str, since: dt.datetime, own_address: str) -> list[dict]:
    """What came back after an e-mail: in its thread, and in new e-mails from the same company."""
    tok = gm.access_token(refresh_token)
    wanted = ["From", "Subject", "Auto-Submitted", "X-Autoreply"]
    thread = gm._get(f"/threads/{thread_id}", tok, format="metadata", metadataHeaders=wanted)
    found = list(thread.get("messages", []))
    seen = {m.get("id") for m in found}
    query = f"from:{sender_filter(to)} after:{int(since.timestamp())} -category:promotions -category:social"
    for hit in gm._get("/messages", tok, q=query, maxResults=10, includeSpamTrash="true").get("messages", []):
        if hit["id"] not in seen:
            found.append(gm._get(f"/messages/{hit['id']}", tok, format="metadata", metadataHeaders=wanted))
    out = []
    for m in found:
        h = {x["name"].lower(): x["value"] for x in m.get("payload", {}).get("headers", [])}
        if own_address.lower() in h.get("from", "").lower() or "DRAFT" in m.get("labelIds", []):
            continue
        at = dt.datetime.fromtimestamp(int(m.get("internalDate") or 0) / 1000, dt.UTC)
        out.append(
            {
                "from": h.get("from", "")[:300],
                "subject": h.get("subject", "")[:400],
                "at": at.isoformat(),
                "kind": answer_kind(h),
                "link": gm.web_link(f"gmail-{m.get('threadId') or thread_id}"),
            }
        )
    return sorted(out, key=lambda a: a["at"])
