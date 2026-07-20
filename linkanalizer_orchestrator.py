"""Orquestador con proveedor configurable: local (Ollama) o Codex SDK."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from typing import Any

import linkanalizer_core as core
from linkanalizer_scraper import capture_url

OLLAMA_URL = os.getenv("LINKANALYZER_OLLAMA_URL", "http://192.168.18.100:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("LINKANALYZER_OLLAMA_MODEL", "redia-fast")
LOCAL_PROVIDER = os.getenv("LINKANALYZER_LOCAL_PROVIDER", "ollama").lower()
LOCAL_TIMEOUT = int(os.getenv("LINKANALYZER_LOCAL_TIMEOUT", "300"))

_ACTIVE: set[str] = set()
_LOCK = threading.Lock()


def _build_analysis_prompt(job: dict, snapshot: dict) -> str:
    pub = snapshot.get("publication", {})
    comments = snapshot.get("comments", [])
    comments_text = ""
    for c in comments[:30]:
        comments_text += f"  #{c.get('index', '?')}: {c.get('raw_text', '')}\n"

    analysis_labels = ", ".join(job.get("analysis_labels", [job.get("request_type", "resumen")]))
    verification_requested = "verificacion" in job.get("analysis_types", [])

    return f"""Eres el motor de análisis de LinkAnalizer. Analiza el siguiente contenido web capturado.

FUENTE: {job.get('source_label', 'Desconocida')}
URL: {job.get('url', 'N/A')}
ANÁLISIS SOLICITADO: {analysis_labels}
CONTEXTO: {job.get('context', 'Sin contexto adicional')}

CONTENIDO CAPTURADO:
Título: {pub.get('title', 'Sin título')}
Descripción: {pub.get('meta_description', '')}
Texto principal:
{pub.get('raw_text', '')[:8000]}

{"COMENTARIOS VISIBLES:" if comments_text else ""}{comments_text or "No hay comentarios visibles."}

Responde SOLAMENTE con un objeto JSON válido (sin markdown, sin ```json, sin texto antes o después) con esta estructura:
{{
  "summary": "resumen ejecutivo del contenido en 2-3 oraciones",
  "publication_context": "contexto de la publicación",
  "sentiment": {{
    "positive": {{"count": 0, "percentage": 0}},
    "neutral": {{"count": 0, "percentage": 0}},
    "negative": {{"count": 0, "percentage": 0}},
    "interpretation": "interpretación general del sentimiento"
  }},
  "metrics": {{
    "reactions": null,
    "comments": {snapshot.get('available_comments', 0)},
    "shares": null,
    "reaction_breakdown": []
  }},
  "sample": {{
    "visible_comments_analyzed": {len(comments)},
    "sampling_note": "muestra capturada por scraping directo"
  }},
  "themes": [
    {{"name": "tema", "mentions": 0, "percentage": 0, "explanation": "descripción"}}
  ],
  "risks": [],
  "recommendations": [],
  "limitations": ["Análisis generado por proveedor local sin acceso a métricas detalladas"]
}}

Reglas:
- No inventes métricas que no estén en los datos. Usa null si no están disponibles.
- Los porcentajes de sentimiento deben sumar 100.
- Redacta TODO en español.
- Responde SOLO con el JSON, sin explicaciones adicionales."""


def _extract_json_from_text(text: str) -> dict | None:
    """Extraer JSON de un texto que puede contener markdown o texto adicional."""
    text = text.strip()
    match = re.search(r"```json\s*(.*?)\s*```", text, re.S)
    if match:
        text = match.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            pass
    return None


def local_ollama_available() -> bool:
    if LOCAL_PROVIDER != "ollama":
        return False
    curl_bin = shutil.which("curl")
    if not curl_bin:
        return False
    try:
        result = subprocess.run(
            [curl_bin, "-s", "-m", "5", f"{OLLAMA_URL}/api/tags"],
            capture_output=True, text=True, timeout=10,
        )
        return result.returncode == 0 and '"models"' in result.stdout
    except Exception:
        return False


def _call_ollama(prompt: str) -> str:
    """Llamar a Ollama API (generate) via curl y devolver la respuesta."""
    curl_bin = shutil.which("curl")
    if not curl_bin:
        raise RuntimeError("curl no está disponible en el sistema.")

    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3},
    })

    result = subprocess.run(
        [curl_bin, "-s", "-m", str(LOCAL_TIMEOUT),
         f"{OLLAMA_URL}/api/generate", "-d", payload],
        capture_output=True, text=True, timeout=LOCAL_TIMEOUT + 60,
        encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"curl falló con código {result.returncode}: {result.stderr[:500]}")
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Ollama devolvió JSON inválido: {result.stdout[:300]}") from exc
    return data.get("response", "")


def run_local_analysis(job: dict, snapshot: dict) -> dict:
    """Ejecutar análisis completo usando proveedor local (Ollama)."""
    prompt = _build_analysis_prompt(job, snapshot)
    raw_response = _call_ollama(prompt)
    report = _extract_json_from_text(raw_response)
    if not report:
        raise RuntimeError(
            "El proveedor local no devolvió JSON válido. "
            "Intenta con un modelo más grande o verifica la conexión."
        )
    required = ["summary", "sentiment", "themes"]
    for key in required:
        if key not in report:
            report[key] = {} if key != "themes" else []
    return report


def run_orchestrated_job(job_id: str, save_job_fn, load_job_fn, save_snapshot_fn) -> None:
    """Pipeline completo: Captura → Análisis local → Informe."""
    try:
        job = load_job_fn(job_id)
        if not job:
            return

        job["status"] = "Capturando contenido"
        job["handoff"] = "Scraping propio en progreso..."
        job.pop("error", None)
        save_job_fn(job)

        snapshot = capture_url(job["url"], job.get("source", "web"), job.get("connection_type", "public_url"))
        saved_job = save_snapshot_fn(job_id, snapshot)

        job = load_job_fn(job_id) or saved_job
        job["status"] = "Analizando con proveedor local"
        job["handoff"] = f"Análisis en curso con {OLLAMA_MODEL}..."
        save_job_fn(job)

        report = run_local_analysis(job, snapshot)

        job = load_job_fn(job_id) or job
        job["status"] = "Completado"
        job["handoff"] = f"Análisis generado por {OLLAMA_MODEL}"
        job["completed_at"] = core.utc_now()
        job["result"] = report
        job["report_producer"] = f"local:{OLLAMA_MODEL}"
        job["provider"] = {
            "name": "ollama",
            "model": OLLAMA_MODEL,
            "url": OLLAMA_URL,
        }
        job.pop("error", None)
        save_job_fn(job)
        core.append_audit_event("report_save", actor_hash="system", job_id=job_id)

    except (core.ValidationError, RuntimeError, OSError) as exc:
        job = load_job_fn(job_id)
        if job:
            job["status"] = "Error"
            job["error"] = str(exc)
            save_job_fn(job)
    finally:
        with _LOCK:
            _ACTIVE.discard(job_id)


def schedule_local_job(
    job_id: str,
    save_job_fn,
    load_job_fn,
    save_snapshot_fn,
) -> bool:
    """Agendar un análisis con proveedor local en un hilo separado."""
    if not local_ollama_available():
        return False
    with _LOCK:
        if job_id in _ACTIVE:
            return True
        _ACTIVE.add(job_id)
    threading.Thread(
        target=run_orchestrated_job,
        args=(job_id, save_job_fn, load_job_fn, save_snapshot_fn),
        daemon=True,
        name=f"local-{job_id}",
    ).start()
    return True
