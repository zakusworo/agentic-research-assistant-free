"""Free web tools — substitusi untuk Olostep.

- Search: DuckDuckGo (tanpa API key)
- Scrape: Trafilatura → Jina Reader fallback (keduanya gratis)
"""
from __future__ import annotations

import asyncio
from typing import Any

import httpx
import trafilatura

try:
    from ddgs import DDGS  # paket terbaru
except ImportError:  # pragma: no cover
    from duckduckgo_search import DDGS  # type: ignore

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
HTTP_TIMEOUT = 20.0


async def search_web(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """Cari di DuckDuckGo → daftar {title, url, snippet}."""

    def _do_search() -> list[dict[str, Any]]:
        with DDGS() as ddgs:
            return list(ddgs.text(query, max_results=max_results))

    try:
        raw = await asyncio.to_thread(_do_search)
    except Exception:
        return []

    out: list[dict[str, str]] = []
    for r in raw:
        url = r.get("href") or r.get("url") or ""
        if not url:
            continue
        out.append(
            {
                "title": (r.get("title") or "").strip(),
                "url": url,
                "snippet": (r.get("body") or "").strip(),
            }
        )
    return out


async def scrape_url(url: str, max_chars: int = 8000) -> str:
    """Ambil + ekstraksi teks bersih dari URL.

    Strategi:
    1) httpx + trafilatura (cepat, kualitas tinggi)
    2) Jina Reader fallback (https://r.jina.ai/<url>, gratis, no key)
    """
    # 1) trafilatura
    try:
        async with httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT},
            timeout=HTTP_TIMEOUT,
            follow_redirects=True,
        ) as client:
            resp = await client.get(url)
            if resp.status_code == 200 and resp.text:
                extracted = trafilatura.extract(
                    resp.text,
                    include_comments=False,
                    include_tables=False,
                    favor_recall=True,
                )
                if extracted and len(extracted.strip()) > 200:
                    return extracted[:max_chars]
    except Exception:
        pass

    # 2) Jina Reader fallback
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            resp = await client.get(f"https://r.jina.ai/{url}")
            if resp.status_code == 200 and resp.text.strip():
                return resp.text[:max_chars]
    except Exception:
        pass

    return ""


async def search_and_scrape(
    query: str, max_results: int = 5, max_chars: int = 8000
) -> list[dict[str, str]]:
    """Search + scrape semua URL paralel. Buang yang gagal di-scrape."""
    hits = await search_web(query, max_results=max_results)
    if not hits:
        return []

    contents = await asyncio.gather(
        *(scrape_url(h["url"], max_chars=max_chars) for h in hits),
        return_exceptions=True,
    )

    out: list[dict[str, str]] = []
    for h, c in zip(hits, contents):
        if isinstance(c, Exception) or not c:
            continue
        out.append({**h, "content": c})
    return out
