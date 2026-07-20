"""Captura propia de contenido de enlaces públicos con stdlib Python."""

from __future__ import annotations

import html
import re
import urllib.error
import urllib.request
from urllib.parse import urlparse

import linkanalizer_core as core

_TIMEOUT = 15
_MAX_BYTES = 512_000
_USER_AGENT = (
    "Mozilla/5.0 (compatible; LinkAnalizer/0.3; +https://github.com/PRojas01/SP-Linkanalizer)"
)


def _strip_tags(raw_html: str) -> str:
    """Eliminar etiquetas HTML y devolver texto plano legible."""
    text = re.sub(r"<script[^>]*>.*?</script>", "", raw_html, flags=re.S | re.I)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?\s*>", "\n", text, flags=re.I)
    text = re.sub(r"</(p|div|h[1-6]|li|tr|blockquote|section|article)>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_meta(raw_html: str, name: str) -> str:
    pattern = rf'<meta[^>]*name=["\']?{re.escape(name)}["\']?[^>]*content=["\']([^"\']+)["\']'
    match = re.search(pattern, raw_html, re.I)
    if not match:
        pattern = rf'<meta[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']?{re.escape(name)}["\']?'
        match = re.search(pattern, raw_html, re.I)
    return html.unescape(match.group(1).strip()) if match else ""


def _extract_title(raw_html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.S | re.I)
    return html.unescape(match.group(1).strip()) if match else ""


def _fetch_url(url: str) -> tuple[str, str]:
    """Descargar contenido de URL pública. Retorna (content_type, body)."""
    check = core.is_url_safe(url)
    if not check.get("valid") or check.get("blocked"):
        error = check.get("error", "URL no válida o bloqueada.")
        raise core.ValidationError(error)

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": _USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
            "Accept-Language": "es;q=0.9,en;q=0.7",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            content_type = resp.headers.get("Content-Type", "")
            body_bytes = resp.read(_MAX_BYTES + 1)
            if len(body_bytes) > _MAX_BYTES:
                body_bytes = body_bytes[:_MAX_BYTES]
            charset = "utf-8"
            if "charset=" in content_type:
                charset = content_type.split("charset=")[-1].split(";")[0].strip()
            try:
                body = body_bytes.decode(charset, errors="replace")
            except (LookupError, UnicodeDecodeError):
                body = body_bytes.decode("utf-8", errors="replace")
            return content_type, body
    except urllib.error.HTTPError as exc:
        raise core.ValidationError(
            f"Error HTTP {exc.code} al acceder a la URL: {exc.reason}"
        ) from exc
    except urllib.error.URLError as exc:
        raise core.ValidationError(
            f"No se pudo conectar con la URL: {exc.reason}"
        ) from exc
    except TimeoutError:
        raise core.ValidationError("La URL tardó demasiado en responder (timeout).")


def capture_url(url: str, source: str = "web", connection_type: str = "public_url") -> dict:
    """
    Capturar contenido de una URL pública y devolver un snapshot compatible
    con el esquema de linkAnalizer.

    Respetando SSRF: solo URLs con IPs públicas.
    """
    core.validate_source_url(url, source)

    content_type, raw_html = _fetch_url(url)

    is_html = "text/html" in content_type or "xhtml" in content_type

    title = _extract_title(raw_html) if is_html else ""
    meta_desc = _extract_meta(raw_html, "description") if is_html else ""
    body_text = _strip_tags(raw_html) if is_html else raw_html

    max_len = 15_000
    truncated = len(body_text) > max_len
    raw_text = body_text[:max_len]

    normalized_text = raw_text
    if title:
        normalized_text = f"{title}\n\n{normalized_text}"
    if meta_desc and meta_desc not in normalized_text[:500]:
        normalized_text = f"{meta_desc}\n\n{normalized_text}"

    publication = {
        "raw_text": raw_text,
        "normalized_text": normalized_text.strip(),
        "is_complete": not truncated,
        "truncation_reason": "Contenido truncado por tamaño máximo" if truncated else None,
        "extraction_method": "dom",
        "title": title,
        "meta_description": meta_desc,
        "content_type": content_type,
        "url_fetched": url,
    }

    snapshot = {
        "publication": publication,
        "comments": [],
        "sampling_method": "scraping_directo",
        "available_comments": 0,
        "metrics": {
            "reactions": None,
            "comments": None,
            "shares": None,
        },
        "captured_at": core.utc_now(),
        "capture_method": "linkanalizer_scraper",
    }
    return snapshot
