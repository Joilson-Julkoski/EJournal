"""Envia o EPUB como anexo pro endereço @kindle.com via Gmail SMTP."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path

from .config import Config

logger = logging.getLogger(__name__)

_SMTP_HOST = "smtp.gmail.com"
_SMTP_PORT = 465  # SSL


def send_to_kindle(epub_path: Path, config: Config) -> None:
    """Envia o EPUB pro Kindle. Levanta exceção se o envio falhar."""
    secrets = config.secrets

    msg = EmailMessage()
    msg["From"] = secrets.gmail_user
    msg["To"] = secrets.kindle_email
    msg["Subject"] = epub_path.stem  # Send-to-Kindle aceita EPUB; assunto é só rótulo.
    msg.set_content("Seu jornal diário em anexo. — EJournal")

    data = epub_path.read_bytes()
    msg.add_attachment(
        data,
        maintype="application",
        subtype="epub+zip",
        filename=epub_path.name,
    )

    logger.info("Enviando %s (%d KB) para %s", epub_path.name, len(data) // 1024,
                secrets.kindle_email)
    with smtplib.SMTP_SSL(_SMTP_HOST, _SMTP_PORT) as smtp:
        smtp.login(secrets.gmail_user, secrets.gmail_app_password)
        smtp.send_message(msg)
    logger.info("Email enviado com sucesso.")
