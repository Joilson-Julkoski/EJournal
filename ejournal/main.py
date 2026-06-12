"""Orquestra o pipeline do EJournal: feeds -> dedup -> resumo -> EPUB -> email."""

from __future__ import annotations

import argparse
import logging
import sys

from . import config as config_mod
from . import feeds, state, summarize
from .epub_builder import build_epub
from .mailer import send_to_kindle

logger = logging.getLogger("ejournal")


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def run(*, dry_run: bool = False, no_send: bool = False) -> int:
    cfg = config_mod.load_config()

    articles = feeds.fetch_all(cfg)
    articles = state.filter_unseen(articles)
    if not articles:
        logger.info("Nenhuma matéria nova hoje. Encerrando sem enviar.")
        return 0

    if dry_run:
        logger.info("[dry-run] %d matérias novas; pulando LLM/EPUB/email.", len(articles))
        for a in articles:
            logger.info("  - [%s] %s", a.feed_name, a.title)
        return 0

    summarize.summarize_articles(articles, cfg)
    overview = summarize.generate_overview(articles, cfg) if cfg.daily_overview else ""

    epub_path = build_epub(articles, cfg, overview)

    if no_send:
        logger.info("[no-send] EPUB em %s; pulando email e dedup.", epub_path)
        return 0

    send_to_kindle(epub_path, cfg)
    state.mark_seen(articles)  # só marca como visto após o envio dar certo
    logger.info("Jornal do dia entregue. ✅")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EJournal — jornal diário pro Kindle.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Lista as matérias novas sem chamar LLM, gerar EPUB ou enviar.")
    parser.add_argument("--no-send", action="store_true",
                        help="Gera o EPUB mas não envia por email (não marca como visto).")
    parser.add_argument("-v", "--verbose", action="store_true", help="Log em nível DEBUG.")
    args = parser.parse_args(argv)

    _setup_logging(args.verbose)
    try:
        return run(dry_run=args.dry_run, no_send=args.no_send)
    except Exception:  # noqa: BLE001
        logger.exception("Falha na execução do EJournal.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
