"""Gera resumos das matérias usando o Gemini."""

from __future__ import annotations

import logging
import time

from google import genai

from .config import Config
from .feeds import Article

logger = logging.getLogger(__name__)

# Backoff simples entre chamadas pra respeitar o rate limit do tier gratuito.
_REQUEST_DELAY_S = 1.0
_MAX_RETRIES = 3
# Limita o texto enviado pra LLM (economiza tokens; o começo basta pra resumir).
_MAX_INPUT_CHARS = 6000


def _summary_prompt(article: Article, config: Config) -> str:
    body = article.raw_text[:_MAX_INPUT_CHARS] or "(sem conteúdo no feed)"
    return (
        f"Resuma a matéria abaixo em {config.summary_sentences} frases, "
        f"em {config.language}, com tom jornalístico neutro. "
        "Não invente fatos que não estejam no texto. "
        "Responda apenas com o resumo, sem preâmbulo.\n\n"
        f"Título: {article.title}\n"
        f"Fonte: {article.feed_name}\n\n"
        f"Conteúdo:\n{body}"
    )


def _generate(client: genai.Client, model: str, prompt: str) -> str:
    last_exc: Exception | None = None
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            resp = client.models.generate_content(model=model, contents=prompt)
            return (resp.text or "").strip()
        except Exception as exc:  # noqa: BLE001 — rede/rate limit
            last_exc = exc
            wait = _REQUEST_DELAY_S * 2 ** attempt
            logger.warning("Gemini falhou (tentativa %d/%d): %s — aguardando %.1fs",
                           attempt, _MAX_RETRIES, exc, wait)
            time.sleep(wait)
    raise RuntimeError(f"Gemini falhou após {_MAX_RETRIES} tentativas") from last_exc


def summarize_articles(articles: list[Article], config: Config) -> None:
    """Preenche `summary`/`summarized` de cada Article (in place)."""
    client = genai.Client(api_key=config.secrets.gemini_api_key)
    for i, article in enumerate(articles, 1):
        logger.info("Resumindo %d/%d: %s", i, len(articles), article.title[:80])
        try:
            article.summary = _generate(client, config.gemini_model, _summary_prompt(article, config))
            article.summarized = bool(article.summary)
        except Exception:  # noqa: BLE001 — fallback pro resumo do próprio feed
            logger.exception("Não consegui resumir; usando texto do feed como fallback.")
            article.summary = article.raw_text[:500] or "(resumo indisponível)"
            article.summarized = False
        time.sleep(_REQUEST_DELAY_S)


def generate_overview(articles: list[Article], config: Config) -> str:
    """Gera um 'Resumo do dia' a partir dos títulos/resumos das matérias."""
    if not articles:
        return ""
    client = genai.Client(api_key=config.secrets.gemini_api_key)
    bullets = "\n".join(f"- {a.title} ({a.feed_name}): {a.summary}" for a in articles)
    prompt = (
        f"Abaixo estão as manchetes e resumos do dia. Escreva, em {config.language}, "
        "um parágrafo curto (3 a 5 frases) destacando os assuntos mais relevantes do dia. "
        "Tom jornalístico, sem inventar. Responda apenas com o parágrafo.\n\n"
        f"{bullets[:_MAX_INPUT_CHARS]}"
    )
    try:
        return _generate(client, config.gemini_model, prompt)
    except Exception:  # noqa: BLE001
        logger.exception("Falha ao gerar overview do dia; seguindo sem ele.")
        return ""
