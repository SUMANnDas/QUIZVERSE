"""Extensible email service with SMTP delivery and local outbox fallback for offline/dev testing."""

import asyncio
from datetime import datetime, timezone
from email.message import EmailMessage
import json
from pathlib import Path
import smtplib
import uuid

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("quizverse.email")


class EmailService:
    """Delivers transactional emails via SMTP or local_outbox without blocking core workflows."""

    def __init__(self) -> None:
        self.outbox_dir = Path(__file__).resolve().parents[2] / "local_outbox"

    async def send_email(self, to_email: str, subject: str, body_text: str, metadata: dict | None = None) -> bool:
        settings = get_settings()
        if settings.EMAIL_TRANSPORT == "smtp" and settings.SMTP_HOST:
            try:
                await asyncio.to_thread(self._send_smtp_sync, to_email, subject, body_text)
                return True
            except Exception as exc:
                logger.error("SMTP email delivery failed", extra={"extra_data": {"to": to_email, "error": str(exc)}})
                return False

        # Local outbox fallback so verification/reset flows work deterministically without SMTP credentials
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        record = {
            "id": str(uuid.uuid4()),
            "to": to_email,
            "from": settings.EMAIL_FROM,
            "subject": subject,
            "body": body_text,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        out_path = self.outbox_dir / f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{record['id'][:8]}.json"
        out_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        logger.info("Email written to local outbox", extra={"extra_data": {"to": to_email, "subject": subject}})
        return True

    def _send_smtp_sync(self, to_email: str, subject: str, body_text: str) -> None:
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to_email
        msg.set_content(body_text)

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)


email_service = EmailService()
