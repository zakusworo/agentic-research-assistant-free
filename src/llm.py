"""LLM client setup — free OpenAI-compatible providers.

Mendukung Groq, Google Gemini (via OpenAI-compatible endpoint),
dan OpenRouter. Semua bisa dipakai gratis tanpa kartu kredit.
"""
from __future__ import annotations

import os

from openai import AsyncOpenAI

PROVIDERS = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "env_key": "GROQ_API_KEY",
        "env_model": "GROQ_MODEL",
        "default_model": "llama-3.3-70b-versatile",
        "console": "https://console.groq.com/keys",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "env_key": "GEMINI_API_KEY",
        "env_model": "GEMINI_MODEL",
        "default_model": "gemini-2.0-flash",
        "console": "https://aistudio.google.com/apikey",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "env_key": "OPENROUTER_API_KEY",
        "env_model": "OPENROUTER_MODEL",
        "default_model": "meta-llama/llama-3.3-70b-instruct:free",
        "console": "https://openrouter.ai/keys",
    },
}


def get_client(provider: str | None = None) -> tuple[AsyncOpenAI, str]:
    """Return (AsyncOpenAI client, model name) untuk provider yang dipilih."""
    provider = (provider or os.getenv("LLM_PROVIDER", "groq")).lower()
    if provider not in PROVIDERS:
        raise ValueError(
            f"Provider tidak dikenali: {provider!r}. "
            f"Pilihan: {', '.join(PROVIDERS)}"
        )
    cfg = PROVIDERS[provider]
    api_key = os.getenv(cfg["env_key"])
    if not api_key:
        raise RuntimeError(
            f"{cfg['env_key']} belum di-set. Dapatkan gratis di {cfg['console']}"
        )
    model = os.getenv(cfg["env_model"], cfg["default_model"])
    client = AsyncOpenAI(api_key=api_key, base_url=cfg["base_url"])
    return client, model
