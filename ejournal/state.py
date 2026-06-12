"""Dedup: lembra quais matérias já foram enviadas pra não repetir."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT
from .feeds import Article

logger = logging.getLogger(__name__)

STATE_DIR = ROOT / "state"
SEEN_FILE = STATE_DIR / "seen.json"

# Esquece IDs com mais de N dias pra não inchar o arquivo pra sempre.
_RETENTION_DAYS = 30


def _load() -> dict[str, str]:
    if not SEEN_FILE.exists():
        return {}
    try:
        return json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        logger.warning("seen.json ilegível; recomeçando o estado do zero.")
        return {}


def filter_unseen(articles: list[Article]) -> list[Article]:
    """Remove matérias cujo uid já foi enviado em execuções anteriores."""
    seen = _load()
    unseen = [a for a in articles if a.uid not in seen]
    logger.info("Matérias novas após dedup: %d (de %d)", len(unseen), len(articles))
    return unseen


def mark_seen(articles: list[Article]) -> None:
    """Marca as matérias como enviadas e poda entradas antigas."""
    seen = _load()
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    for article in articles:
        seen[article.uid] = today

    # Poda IDs antigos.
    cutoff = now.timestamp() - _RETENTION_DAYS * 86400
    pruned = {
        uid: day
        for uid, day in seen.items()
        if datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() >= cutoff
    }

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    SEEN_FILE.write_text(json.dumps(pruned, ensure_ascii=False, indent=0), encoding="utf-8")
    logger.info("Estado atualizado: %d ids registrados.", len(pruned))
