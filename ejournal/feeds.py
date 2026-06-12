"""Busca, parseia e normaliza matérias dos feeds RSS/Atom."""

from __future__ import annotations

import hashlib
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from html import unescape

import feedparser

from .config import Config, Feed

logger = logging.getLogger(__name__)

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


@dataclass
class Article:
    feed_name: str
    feed_category: str
    title: str
    link: str
    author: str
    published: datetime | None
    raw_text: str            # texto base (limpo) pro prompt da LLM
    uid: str                 # identificador estável pro dedup
    summary: str = ""        # preenchido depois pelo summarize.py
    summarized: bool = field(default=False)


def _strip_html(value: str) -> str:
    if not value:
        return ""
    text = _TAG_RE.sub(" ", value)
    text = unescape(text)
    return _WS_RE.sub(" ", text).strip()


def _entry_text(entry) -> str:
    if entry.get("content"):
        return _strip_html(entry["content"][0].get("value", ""))
    return _strip_html(entry.get("summary", "") or entry.get("description", ""))


def _entry_datetime(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        parsed = entry.get(key)
        if parsed:
            return datetime.fromtimestamp(time.mktime(parsed), tz=timezone.utc)
    return None


def _entry_uid(entry, link: str, title: str) -> str:
    base = entry.get("id") or entry.get("guid") or f"{link}|{title}"
    return hashlib.sha1(base.encode("utf-8", "replace")).hexdigest()


def _fetch_feed(feed: Feed, cutoff: datetime, limit: int) -> list[Article]:
    logger.info("Buscando feed %s (%s)", feed.name, feed.url)
    parsed = feedparser.parse(feed.url)
    if parsed.bozo:
        logger.warning("Feed %s teve aviso de parse: %s", feed.name, parsed.bozo_exception)

    articles: list[Article] = []
    for entry in parsed.entries:
        published = _entry_datetime(entry)
        if published is not None and published < cutoff:
            continue
        title = _strip_html(entry.get("title", "")) or "(sem título)"
        link = entry.get("link", "")
        articles.append(
            Article(
                feed_name=feed.name,
                feed_category=feed.category,
                title=title,
                link=link,
                author=_strip_html(entry.get("author", "")),
                published=published,
                raw_text=_entry_text(entry),
                uid=_entry_uid(entry, link, title),
            )
        )

    # Mais recentes primeiro; entries sem data vão pro fim.
    articles.sort(key=lambda a: a.published or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return articles[:limit]


def fetch_all(config: Config) -> list[Article]:
    """Devolve as matérias de todos os feeds dentro da janela de tempo."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=config.window_hours)
    articles: list[Article] = []
    for feed in config.feeds:
        try:
            articles.extend(_fetch_feed(feed, cutoff, config.max_articles_per_feed))
        except Exception:  # noqa: BLE001 — um feed quebrado não derruba o resto
            logger.exception("Falha ao buscar feed %s", feed.name)
    logger.info("Total de matérias coletadas (na janela): %d", len(articles))
    return articles
