"""Monta o EPUB do jornal a partir das matérias resumidas."""

from __future__ import annotations

import logging
from collections import OrderedDict
from datetime import date
from html import escape
from pathlib import Path

from ebooklib import epub

from .config import ROOT, Config
from .feeds import Article

logger = logging.getLogger(__name__)

OUT_DIR = ROOT / "out"

_CSS = """
body { font-family: serif; line-height: 1.5; }
h1 { font-size: 1.6em; }
h2 { font-size: 1.3em; border-bottom: 1px solid #ccc; padding-bottom: 0.2em; }
h3 { font-size: 1.1em; margin-bottom: 0.1em; }
.meta { color: #666; font-size: 0.85em; margin-top: 0; }
.overview { font-style: italic; }
a { text-decoration: none; }
"""


def _article_html(article: Article) -> str:
    meta_parts = [escape(article.feed_name)]
    if article.author:
        meta_parts.append(escape(article.author))
    if article.published:
        meta_parts.append(article.published.strftime("%d/%m/%Y %H:%M"))
    meta = " · ".join(meta_parts)

    title = escape(article.title)
    if article.link:
        title = f'<a href="{escape(article.link)}">{title}</a>'

    summary = escape(article.summary).replace("\n", "<br/>")
    return f"<h3>{title}</h3>\n<p class='meta'>{meta}</p>\n<p>{summary}</p>\n"


def build_epub(articles: list[Article], config: Config, overview: str = "") -> Path:
    """Cria o EPUB e devolve o caminho do arquivo gerado."""
    today = date.today()
    title = f"{config.title} — {today.strftime('%d/%m/%Y')}"

    book = epub.EpubBook()
    book.set_identifier(f"ejournal-{today.isoformat()}")
    book.set_title(title)
    book.set_language(config.language[:2] or "pt")
    book.add_author("EJournal")

    css = epub.EpubItem(
        uid="style", file_name="style/main.css", media_type="text/css", content=_CSS
    )
    book.add_item(css)

    chapters: list[epub.EpubHtml] = []

    # Capítulo de overview (opcional).
    if overview:
        intro = epub.EpubHtml(title="Resumo do dia", file_name="overview.xhtml",
                              lang=config.language[:2] or "pt")
        intro.content = (
            f"<h1>{escape(title)}</h1>\n"
            f"<h2>Resumo do dia</h2>\n<p class='overview'>{escape(overview)}</p>"
        )
        intro.add_item(css)
        book.add_item(intro)
        chapters.append(intro)

    # Agrupa por feed, preservando a ordem de aparição.
    groups: "OrderedDict[str, list[Article]]" = OrderedDict()
    for article in articles:
        groups.setdefault(article.feed_name, []).append(article)

    for i, (feed_name, items) in enumerate(groups.items()):
        chap = epub.EpubHtml(title=feed_name, file_name=f"feed_{i}.xhtml",
                             lang=config.language[:2] or "pt")
        body = f"<h2>{escape(feed_name)}</h2>\n" + "\n".join(_article_html(a) for a in items)
        chap.content = body
        chap.add_item(css)
        book.add_item(chap)
        chapters.append(chap)

    book.toc = tuple(chapters)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", *chapters]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"jornal-{today.isoformat()}.epub"
    epub.write_epub(str(out_path), book)
    logger.info("EPUB gerado: %s (%d matérias)", out_path, len(articles))
    return out_path
