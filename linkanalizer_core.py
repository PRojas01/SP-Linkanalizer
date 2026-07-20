"""Dominio compartido por la aplicación web y el servidor MCP."""

from __future__ import annotations

import ipaddress
import json
import os
import secrets
import hashlib
import socket
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = (
    Path(os.getenv("LOCALAPPDATA", str(ROOT / "data"))) / "LinkAnalizer" / "jobs"
    if os.name == "nt"
    else ROOT / "data" / "jobs"
)
JOBS_DIR = Path(
    os.getenv("LINKANALYZER_DATA_DIR", str(DEFAULT_DATA_DIR))
).expanduser()

ANALYSIS_OPTIONS = {
    "resumen": "Resumen ejecutivo",
    "datos": "Datos y métricas",
    "sentimiento": "Sentimientos",
    "temas": "Temas y tendencias",
    "engagement": "Interacción y rendimiento",
    "audiencia": "Perfil de audiencia",
    "preguntas": "Preguntas sin responder",
    "intencion": "Intención y oportunidades",
    "moderacion": "Riesgos y moderación",
    "recomendaciones": "Recomendaciones",
    "verificacion": "Verificación de información",
}

SOURCE_OPTIONS = {
    "facebook": "Facebook",
    "instagram": "Instagram",
    "tiktok": "TikTok",
    "youtube": "YouTube",
    "x": "X / Twitter",
    "linkedin": "LinkedIn",
    "reddit": "Reddit",
    "web": "Sitio web o blog",
    "marketplace": "Marketplace",
    "otro": "Otra fuente",
}

CONNECTION_OPTIONS = {
    "public_url": "Enlace público",
    "supervised_session": "Sesión local supervisada",
    "official_api": "API oficial / conector",
    "exported_data": "Datos exportados",
}

SOURCE_HOSTS = {
    "facebook": ("facebook.com", "fb.com"),
    "instagram": ("instagram.com",),
    "tiktok": ("tiktok.com",),
    "youtube": ("youtube.com", "youtu.be"),
    "x": ("x.com", "twitter.com"),
    "linkedin": ("linkedin.com",),
    "reddit": ("reddit.com", "redd.it"),
}

FORBIDDEN_SNAPSHOT_KEYS = {
    "password",
    "cookie",
    "cookies",
    "token",
    "access_token",
    "authorization",
    "session",
    "session_id",
}


class ValidationError(ValueError):
    """Error de entrada que puede mostrarse al usuario."""


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def audit_log_path() -> Path:
    configured = os.getenv("LINKANALYZER_AUDIT_LOG", "").strip()
    if configured:
        return Path(configured).expanduser()
    return JOBS_DIR / "audit.jsonl"


def actor_hash_from_token(token: str | None) -> str:
    if not token:
        return "system"
    digest = hashlib.sha256(f"linkanalizer-actor:{token}".encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def append_audit_event(action: str, *, actor_hash: str = "system", job_id: str | None = None, status: str = "ok") -> None:
    event = {
        "timestamp": utc_now(),
        "actor_hash": actor_hash or "system",
        "action": action,
        "job_id": job_id,
        "status": status,
    }
    path = audit_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as audit_file:
        audit_file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
    path.chmod(0o600)


def as_options(values: dict[str, str]) -> list[dict[str, str]]:
    return [{"value": value, "label": label} for value, label in values.items()]


def valid_url(value: object) -> bool:
    if not isinstance(value, str) or len(value) > 2_048:
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def is_private_ip(hostname: str) -> bool:
    """Verificar si un hostname resuelve a una IP privada o localhost."""
    try:
        ip = ipaddress.ip_address(hostname)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        # No es una IP, puede ser un dominio
        return False


def _resolve_and_check_private(hostname: str) -> dict:
    """Resolver DNS y verificar si CUALQUIER IP resuelta es privada/localhost."""
    try:
        resolved = socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
        ips = set()
        for family, _, _, _, sockaddr in resolved:
            ip_str = sockaddr[0]
            try:
                ip = ipaddress.ip_address(ip_str)
                if ip.is_private or ip.is_loopback or ip.is_link_local:
                    return {
                        "blocked": True,
                        "error": f"URL bloqueada: {hostname} resuelve a IP privada ({ip_str})",
                        "resolved_ip": ip_str,
                    }
                ips.add(ip_str)
            except ValueError:
                continue
        return {"blocked": False, "resolved_ips": sorted(ips)}
    except (socket.gaierror, OSError):
        return {
            "blocked": True,
            "error": f"URL bloqueada: no se pudo resolver {hostname} (fail-closed)",
        }


def is_url_safe(url: str, source: str = None) -> dict:
    """
    Validar que una URL no apunte a IPs privadas o localhost.
    Resuelve DNS y rechaza si CUALQUIER IP resuelta es privada.
    Retorna un diccionario con el resultado de la validación.
    """
    if not valid_url(url):
        return {"valid": False, "error": "URL no válida"}
    
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    
    # Verificar hostname directo (IP literal)
    if is_private_ip(hostname):
        return {
            "valid": False,
            "error": f"URL bloqueada: {hostname} es una IP privada o localhost",
            "host": hostname,
            "blocked": True
        }
    
    # Verificar si es localhost
    if hostname in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        return {
            "valid": False,
            "error": f"URL bloqueada: {hostname} es localhost",
            "host": hostname,
            "blocked": True
        }
    
    # Resolver DNS y verificar IPs resultantes
    dns_check = _resolve_and_check_private(hostname)
    if dns_check["blocked"]:
        return {
            "valid": False,
            "error": dns_check["error"],
            "host": hostname,
            "resolved_ip": dns_check.get("resolved_ip"),
            "blocked": True
        }
    
    # Allowlist por fuente si se especifica
    if source and source in SOURCE_HOSTS:
        expected_hosts = SOURCE_HOSTS[source]
        host_matches = any(
            hostname == h or hostname.endswith(f".{h}") 
            for h in expected_hosts
        )
        if not host_matches:
            return {
                "valid": True,
                "warning": f"Host {hostname} no coincide con la fuente {source}",
                "host": hostname,
                "resolved_ips": dns_check.get("resolved_ips", []),
                "blocked": False
            }
    
    return {
        "valid": True,
        "host": hostname,
        "resolved_ips": dns_check.get("resolved_ips", []),
        "blocked": False
    }


def validate_source_url(url: str, source: str) -> dict:
    if not valid_url(url):
        raise ValidationError("Pega una URL completa que comience por http:// o https://.")
    if source not in SOURCE_OPTIONS:
        raise ValidationError("Selecciona una red social u otra fuente válida.")
    
    # Validación SSRF: rechazar IPs privadas/localhost (incluye resolución DNS)
    url_check = is_url_safe(url, source)
    if not url_check["valid"]:
        raise ValidationError(url_check["error"])
    
    host = (urlparse(url).hostname or "").lower()
    expected = SOURCE_HOSTS.get(source, ())
    matches = not expected or any(host == item or host.endswith(f".{item}") for item in expected)
    return {
        "valid": True,
        "source": source,
        "source_label": SOURCE_OPTIONS[source],
        "host": host,
        "host_matches_source": matches,
        "warning": None if matches else "El dominio no coincide con la fuente seleccionada.",
        "resolved_ips": url_check.get("resolved_ips", []),
    }


def normalize_analysis_types(payload: dict) -> list[str]:
    raw = payload.get("analysisTypes")
    if raw is None:
        raw = [payload.get("requestType")]
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        raise ValidationError("Selecciona uno o más tipos de análisis.")
    selected = list(dict.fromkeys(item for item in raw if isinstance(item, str)))
    if not selected or any(item not in ANALYSIS_OPTIONS for item in selected):
        raise ValidationError("Selecciona uno o más tipos de análisis válidos.")
    return selected


def save_job(job: dict) -> None:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    path = JOBS_DIR / f"{job['id']}.json"
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(job, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    # Establecer permisos 0600 (solo lectura/escritura para el propietario)
    temporary.chmod(0o600)
    temporary.replace(path)


def load_job(job_id: str) -> dict | None:
    if not job_id or any(char not in "-_" and not char.isalnum() for char in job_id):
        return None
    try:
        return json.loads((JOBS_DIR / f"{job_id}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def list_jobs(limit: int = 25, status: str | None = None) -> list[dict]:
    if not JOBS_DIR.exists():
        return []
    jobs = []
    for path in JOBS_DIR.glob("*.json"):
        try:
            job = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if status and job.get("status") != status:
            continue
        jobs.append(job)
    jobs.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return jobs[: max(1, min(limit, 100))]


def create_job(payload: dict, runtime_available: bool = False, actor_hash: str = "system") -> dict:
    if not isinstance(payload, dict):
        raise ValidationError("Envía un objeto JSON válido.")

    url = payload.get("url", "")
    url = url.strip() if isinstance(url, str) else ""
    source = payload.get("source")
    connection_type = payload.get("connectionType") or payload.get("connection_type")
    context = payload.get("context", "")
    context = context.strip() if isinstance(context, str) else context

    validate_source_url(url, source)
    if connection_type not in CONNECTION_OPTIONS:
        raise ValidationError("Selecciona un método de conexión válido.")
    if not isinstance(context, str) or len(context) > 2_000:
        raise ValidationError("El contexto debe tener menos de 2.000 caracteres.")

    analysis_types = normalize_analysis_types(payload)
    labels = [ANALYSIS_OPTIONS[item] for item in analysis_types]
    job = {
        "id": secrets.token_urlsafe(6),
        "url": url,
        "source": source,
        "source_label": SOURCE_OPTIONS[source],
        "connection_type": connection_type,
        "connection_label": CONNECTION_OPTIONS[connection_type],
        "analysis_types": analysis_types,
        "analysis_labels": labels,
        # Compatibilidad con trabajos y clientes de la primera versión.
        "request_type": analysis_types[0],
        "request_label": labels[0],
        "context": context,
        "created_at": utc_now(),
        "access_mode": CONNECTION_OPTIONS[connection_type],
        "status": "En cola para Codex" if runtime_available else "Pendiente",
        "handoff": "Solicitud recibida por Codex" if runtime_available else "Listo para entregar",
        "provenance": {
            "captured_at": None,
            "sampling_method": None,
            "visible_comments": None,
        },
        "verification_policy": {
            "requested": "verificacion" in analysis_types,
            "preferred_independent_sources": 2,
            "prioritize_primary_sources": True,
        },
    }
    save_job(job)
    append_audit_event("analysis_create", actor_hash=actor_hash, job_id=job["id"])
    return job


def _find_forbidden_key(value: object) -> str | None:
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in FORBIDDEN_SNAPSHOT_KEYS:
                return str(key)
            found = _find_forbidden_key(child)
            if found:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _find_forbidden_key(child)
            if found:
                return found
    return None


def save_snapshot(job_id: str, snapshot: dict, actor_hash: str = "system") -> dict:
    job = load_job(job_id)
    if not job:
        raise ValidationError("Solicitud no encontrada.")
    if not isinstance(snapshot, dict):
        raise ValidationError("El snapshot debe ser un objeto JSON.")
    forbidden = _find_forbidden_key(snapshot)
    if forbidden:
        raise ValidationError(f"El snapshot contiene un campo sensible no permitido: {forbidden}.")

    comments = snapshot.get("comments", [])
    if not isinstance(comments, list) or len(comments) > 5_000:
        raise ValidationError("La colección de comentarios no es válida.")
    publication = snapshot.get("publication")
    if not isinstance(publication, dict) or not isinstance(publication.get("raw_text"), str):
        raise ValidationError("La publicación debe conservar raw_text como texto literal.")
    publication["content_hash"] = hashlib.sha256(
        publication["raw_text"].encode("utf-8")
    ).hexdigest()
    for index, comment in enumerate(comments, start=1):
        if not isinstance(comment, dict) or not isinstance(comment.get("raw_text"), str):
            raise ValidationError(f"El comentario {index} debe conservar raw_text literal.")
        comment["content_hash"] = hashlib.sha256(
            comment["raw_text"].encode("utf-8")
        ).hexdigest()
    snapshot["captured_at"] = snapshot.get("captured_at") or utc_now()
    snapshot["comment_count"] = len(comments)
    available_comments = snapshot.get("available_comments")
    coverage = (
        round(len(comments) / available_comments * 100, 1)
        if isinstance(available_comments, int) and available_comments > 0
        else None
    )
    job["snapshot"] = snapshot
    job["provenance"] = {
        "captured_at": snapshot["captured_at"],
        "sampling_method": snapshot.get("sampling_method", "visible"),
        "visible_comments": len(comments),
        "available_comments": available_comments,
        "coverage_percentage": coverage,
        "publication_complete": publication.get("is_complete", False),
    }
    job["status"] = "Evidencia capturada"
    save_job(job)
    append_audit_event("snapshot_save", actor_hash=actor_hash, job_id=job_id)
    return job


def compute_statistics(job_id: str) -> dict:
    job = load_job(job_id)
    if not job:
        raise ValidationError("Solicitud no encontrada.")
    snapshot = job.get("snapshot")
    if not isinstance(snapshot, dict):
        raise ValidationError("La solicitud todavía no tiene un snapshot.")

    comments = snapshot.get("comments", [])
    available = snapshot.get("available_comments")
    statistics = {
        "comments_total": len(comments),
        "comments_complete": sum(bool(item.get("is_complete")) for item in comments),
        "comments_truncated": sum(not bool(item.get("is_complete")) for item in comments),
        "available_comments": available,
        "coverage_percentage": (
            round(len(comments) / available * 100, 1)
            if isinstance(available, int) and available > 0
            else None
        ),
        "publication_complete": bool(snapshot.get("publication", {}).get("is_complete")),
        "metrics": snapshot.get("metrics", {}),
        "computed_at": utc_now(),
    }
    job["statistics"] = statistics
    save_job(job)
    return statistics


def save_report(job_id: str, report: dict, producer: str = "agent", actor_hash: str = "system") -> dict:
    job = load_job(job_id)
    if not job:
        raise ValidationError("Solicitud no encontrada.")
    if not isinstance(report, dict):
        raise ValidationError("El informe debe ser un objeto JSON.")
    job["result"] = report
    job["status"] = "Completado"
    job["completed_at"] = utc_now()
    job["report_producer"] = producer
    save_job(job)
    append_audit_event("report_save", actor_hash=actor_hash, job_id=job_id)
    return job
