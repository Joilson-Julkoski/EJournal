"""Carrega configuração do config.toml e segredos do ambiente (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

# Raiz do projeto (pasta que contém este pacote).
ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Feed:
    url: str
    name: str = ""
    category: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            self.name = self.url


@dataclass
class Secrets:
    gemini_api_key: str
    gmail_user: str
    gmail_app_password: str
    kindle_email: str


@dataclass
class Config:
    feeds: list[Feed]
    language: str = "pt-BR"
    gemini_model: str = "gemini-2.5-flash"
    window_hours: int = 24
    max_articles_per_feed: int = 10
    summary_sentences: int = 3
    daily_overview: bool = True
    title: str = "Jornal"
    secrets: Secrets = field(default=None)  # type: ignore[assignment]


def _load_secrets() -> Secrets:
    load_dotenv(ROOT / ".env")
    missing = [
        var
        for var in ("GEMINI_API_KEY", "GMAIL_USER", "GMAIL_APP_PASSWORD", "KINDLE_EMAIL")
        if not os.environ.get(var)
    ]
    if missing:
        raise RuntimeError(
            "Variáveis de ambiente faltando no .env: " + ", ".join(missing)
        )
    return Secrets(
        gemini_api_key=os.environ["GEMINI_API_KEY"],
        gmail_user=os.environ["GMAIL_USER"],
        gmail_app_password=os.environ["GMAIL_APP_PASSWORD"],
        kindle_email=os.environ["KINDLE_EMAIL"],
    )


def load_config(path: Path | None = None) -> Config:
    """Lê config.toml + segredos do .env e devolve um Config validado."""
    path = path or (ROOT / "config.toml")
    with open(path, "rb") as fh:
        data = tomllib.load(fh)

    settings = data.get("settings", {})
    feeds = [Feed(**f) for f in data.get("feeds", [])]
    if not feeds:
        raise RuntimeError(f"Nenhum feed configurado em {path}")

    return Config(
        feeds=feeds,
        language=settings.get("language", "pt-BR"),
        gemini_model=settings.get("gemini_model", "gemini-2.5-flash"),
        window_hours=int(settings.get("window_hours", 24)),
        max_articles_per_feed=int(settings.get("max_articles_per_feed", 10)),
        summary_sentences=int(settings.get("summary_sentences", 3)),
        daily_overview=bool(settings.get("daily_overview", True)),
        title=settings.get("title", "Jornal"),
        secrets=_load_secrets(),
    )
