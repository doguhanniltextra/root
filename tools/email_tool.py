import email
import imaplib
from email.header import decode_header

import config


def _decode_str(value: str | None) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    decoded = []
    for part, enc in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(enc or "utf-8", errors="replace"))
        else:
            decoded.append(str(part))
    return " ".join(decoded).strip()


def _extract_body(msg: email.message.Message, max_len: int = 500) -> str:
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if ctype == "text/plain" and "attachment" not in disp:
                payload = part.get_payload(decode=True)
                if payload:
                    body = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
                    break
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            body = payload.decode(msg.get_content_charset() or "utf-8", errors="replace")

    clean = " ".join(body.split())
    return clean[:max_len] + ("…" if len(clean) > max_len else "")

def search_emails(query: str = "", only_unread: bool = False, limit: int = 5) -> dict:
    """IMAP üzerinden Gmail'in yalnızca Primary (Birincil) sekmesini salt okunur olarak arar."""
    if not config.EMAIL_USER or not config.EMAIL_PASS:
        return {"ok": False, "error": ".env içinde EMAIL_USER veya EMAIL_PASS eksik."}

    try:
        mail = imaplib.IMAP4_SSL(config.IMAP_HOST, config.IMAP_PORT)
        mail.login(config.EMAIL_USER, config.EMAIL_PASS)
        mail.select("INBOX", readonly=True)

        # Gmail X-GM-RAW filtresiyle sadece Primary sekmesini hedefle
        raw_parts = ["in:inbox", "category:primary"]
        if only_unread:
            raw_parts.append("is:unread")
        if query.strip():
            q = query.strip().replace('"', "")
            raw_parts.append(f"(from:{q} OR subject:{q})")

        raw_query = " ".join(raw_parts)
        status, data = mail.search(None, "X-GM-RAW", f'"{raw_query}"')
        if status != "OK" or not data or not data[0]:
            mail.logout()
            return {"ok": True, "count": 0, "emails": []}

        msg_ids = data[0].split()
        latest_ids = list(reversed(msg_ids[-max(1, min(limit, 10)):]))

        results = []
        for mid in latest_ids:
            status, msg_data = mail.fetch(mid, "(RFC822)")
            if status != "OK" or not msg_data:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            results.append({
                "from": _decode_str(msg.get("From")),
                "subject": _decode_str(msg.get("Subject")),
                "date": msg.get("Date", ""),
                "snippet": _extract_body(msg),
            })

        mail.logout()
        return {"ok": True, "count": len(results), "emails": results}
    except Exception as e:
        return {"ok": False, "error": str(e)}
