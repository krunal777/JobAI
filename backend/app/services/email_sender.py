import smtplib
import uuid
from abc import ABC, abstractmethod
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import quote

from app.config import get_settings
from app.services.contact_finder import validate_email_syntax


class EmailProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def send_email(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        attachment_path: Optional[Path] = None,
        attachment_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send an email and return {success, message_id, error}."""


class SMTPEmailProvider(EmailProvider):
    provider_name = "smtp"

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str,
        from_name: str = "",
        use_tls: bool = True,
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_email = from_email
        self.from_name = from_name
        self.use_tls = use_tls

    def send_email(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        attachment_path: Optional[Path] = None,
        attachment_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not self.host or not self.from_email:
            return {"success": False, "message_id": None, "error": "SMTP host or sender email is not configured."}
        if not validate_email_syntax(to_email):
            return {"success": False, "message_id": None, "error": f"Invalid recipient email address: '{to_email}'."}

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{self.from_name} <{self.from_email}>" if self.from_name else self.from_email
        msg["To"] = to_email
        msg_id = f"<{uuid.uuid4().hex}@airesumestudio.local>"
        msg["Message-ID"] = msg_id
        msg.set_content(body_text)

        if attachment_path is not None:
            if not attachment_path.exists():
                return {"success": False, "message_id": None, "error": f"Attachment file missing: {attachment_path.name}"}
            data = attachment_path.read_bytes()
            fname = attachment_filename or attachment_path.name
            if fname.lower().endswith(".pdf"):
                maintype, subtype = "application", "pdf"
            else:
                maintype, subtype = "application", "vnd.openxmlformats-officedocument.wordprocessingml.document"
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=fname)

        try:
            if self.port == 465 and not self.use_tls:
                with smtplib.SMTP_SSL(self.host, self.port, timeout=20) as server:
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(self.host, self.port, timeout=20) as server:
                    server.ehlo()
                    if self.use_tls:
                        server.starttls()
                        server.ehlo()
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
            return {"success": True, "message_id": msg_id, "error": None}
        except Exception as exc:
            return {"success": False, "message_id": None, "error": str(exc)}


def get_email_provider(db_settings_row: Any = None) -> Optional[SMTPEmailProvider]:
    cfg = get_settings()
    provider_type = getattr(db_settings_row, "provider_type", "smtp")
    if provider_type == "disabled":
        return None

    host = (getattr(db_settings_row, "smtp_host", "") or cfg.SMTP_HOST).strip()
    port = int(getattr(db_settings_row, "smtp_port", 0) or cfg.SMTP_PORT or 587)
    username = (getattr(db_settings_row, "smtp_username", "") or cfg.SMTP_USERNAME).strip()
    from_email = (getattr(db_settings_row, "smtp_from_email", "") or cfg.SMTP_FROM_EMAIL or username).strip()
    from_name = (getattr(db_settings_row, "smtp_from_name", "") or cfg.SMTP_FROM_NAME).strip()
    use_tls = getattr(db_settings_row, "smtp_use_tls", None)
    if use_tls is None:
        use_tls = cfg.SMTP_USE_TLS

    if not host or not from_email:
        return None

    return SMTPEmailProvider(
        host=host,
        port=port,
        username=username,
        password=cfg.SMTP_PASSWORD,
        from_email=from_email,
        from_name=from_name,
        use_tls=bool(use_tls),
    )


def compose_full_email_text(draft: Any) -> str:
    parts = [draft.greeting, draft.body]
    if draft.relocation_paragraph and draft.relocation_paragraph.strip():
        parts.append(draft.relocation_paragraph)
    parts.append(draft.closing)
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def build_mailto_link(to_email: str, subject: str, body_text: str) -> str:
    return f"mailto:{quote(to_email or '')}?subject={quote(subject or '')}&body={quote(body_text or '')}"
