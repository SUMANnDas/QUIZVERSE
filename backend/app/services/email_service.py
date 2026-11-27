"""Extensible email service with SMTP (SSL & STARTTLS) delivery and local outbox fallback."""

import asyncio
from datetime import datetime, timezone
from email.message import EmailMessage
import json
from pathlib import Path
import smtplib
import ssl
import uuid

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("quizverse.email")


class EmailService:
    """Delivers transactional emails via SMTP (port 465 SSL or 587 STARTTLS) or local_outbox."""

    def __init__(self) -> None:
        self.outbox_dir = Path(__file__).resolve().parents[2] / "local_outbox"

    async def send_email(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: str | None = None,
        metadata: dict | None = None,
    ) -> bool:
        settings = get_settings()
        if settings.EMAIL_TRANSPORT == "smtp" and settings.SMTP_HOST:
            try:
                await asyncio.to_thread(self._send_smtp_sync, to_email, subject, body_text, body_html)
                logger.info("SMTP email sent successfully", extra={"extra_data": {"to": to_email, "subject": subject}})
                return True
            except Exception as exc:
                logger.error("SMTP email delivery failed", extra={"extra_data": {"to": to_email, "error": str(exc)}})
                if settings.APP_ENV.lower() == "production":
                    return False
                # In non-production, write to local_outbox so failed SMTP auth does not lose the email payload
                self._write_local_outbox(to_email, settings.effective_from_email, subject, body_text, metadata)
                return False

        self._write_local_outbox(to_email, settings.effective_from_email, subject, body_text, metadata)
        return True

    def _write_local_outbox(
        self,
        to_email: str,
        from_email: str,
        subject: str,
        body_text: str,
        metadata: dict | None,
    ) -> None:
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        record = {
            "id": str(uuid.uuid4()),
            "to": to_email,
            "from": from_email,
            "subject": subject,
            "body": body_text,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        out_path = self.outbox_dir / f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{record['id'][:8]}.json"
        out_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        logger.info("Email written to local outbox", extra={"extra_data": {"to": to_email, "subject": subject}})

    def _send_smtp_sync(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: str | None = None,
    ) -> None:
        settings = get_settings()
        from_addr = settings.effective_from_email
        smtp_user = settings.effective_smtp_user
        security_mode = (settings.SMTP_SECURITY or "").strip().lower()

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_addr
        msg["To"] = to_email
        msg.set_content(body_text)
        if body_html:
            msg.add_alternative(body_html, subtype="html")

        use_implicit_ssl = security_mode == "ssl" or (not security_mode and settings.SMTP_PORT == 465)
        tls_context = ssl.create_default_context()

        if use_implicit_ssl:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15, context=tls_context) as server:
                if smtp_user and settings.SMTP_PASSWORD:
                    server.login(smtp_user, settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
                if security_mode == "starttls" or (security_mode != "none" and settings.SMTP_USE_TLS):
                    server.starttls(context=tls_context)
                if smtp_user and settings.SMTP_PASSWORD:
                    server.login(smtp_user, settings.SMTP_PASSWORD)
                server.send_message(msg)


email_service = EmailService()
