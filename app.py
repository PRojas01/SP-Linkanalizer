"""Servidor web local de LinkAnalizer."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import threading
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import linkanalizer_core as core
import linkanalizer_orchestrator as orchestrator


ROOT = Path(__file__).resolve().parent
JOBS_DIR = core.JOBS_DIR
CODEX_ENABLED = os.getenv("LINKANALYZER_CODEX_ENABLED", "1") != "0"
CODEX_TIMEOUT_SECONDS = int(os.getenv("LINKANALYZER_CODEX_TIMEOUT", "600"))
CODEX_RUNNER = ROOT / "scripts" / "codex_runner.mjs"
NODE_BIN = os.getenv("LINKANALYZER_NODE_BIN", "").strip() or shutil.which("node")
ACTIVE_JOBS: set[str] = set()
ACTIVE_JOBS_LOCK = threading.Lock()

# Token de autenticación local (generado al arrancar, mostrado en consola)
LOCAL_AUTH_TOKEN = secrets.token_urlsafe(32)

ANALYSIS_OPTIONS = core.ANALYSIS_OPTIONS
SOURCE_OPTIONS = core.SOURCE_OPTIONS
CONNECTION_OPTIONS = core.CONNECTION_OPTIONS
valid_url = core.valid_url


def _sync_jobs_dir() -> None:
    core.JOBS_DIR = JOBS_DIR


def save_job(job: dict) -> None:
    _sync_jobs_dir()
    core.save_job(job)


def load_job(job_id: str) -> dict | None:
    _sync_jobs_dir()
    return core.load_job(job_id)


def save_snapshot(job_id: str, snapshot: dict) -> dict:
    _sync_jobs_dir()
    return core.save_snapshot(job_id, snapshot)


def codex_available() -> bool:
    return bool(CODEX_ENABLED and NODE_BIN and CODEX_RUNNER.exists())


def run_codex_job(job_id: str) -> None:
    try:
        job = load_job(job_id)
        if not job:
            return
        job["status"] = "Analizando con Codex"
        job["handoff"] = "Codex está leyendo la fuente autorizada"
        job["started_at"] = core.utc_now()
        job.pop("error", None)
        save_job(job)

        completed = subprocess.run(
            [NODE_BIN, str(CODEX_RUNNER)],
            input=json.dumps(job, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=ROOT,
            timeout=CODEX_TIMEOUT_SECONDS,
            check=False,
        )
        try:
            response = json.loads(completed.stdout)
        except json.JSONDecodeError as error:
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(detail[-1_000:] or "Codex no devolvió JSON válido.") from error
        if completed.returncode != 0 or not response.get("ok"):
            raise RuntimeError(response.get("error") or "Codex no pudo completar el análisis.")

        save_snapshot(job_id, response.get("evidence"))
        job = load_job(job_id) or job
        job["status"] = "Completado"
        job["handoff"] = "Análisis generado por Codex"
        job["completed_at"] = core.utc_now()
        job["codex"] = {
            "thread_id": response.get("thread_id"),
            "runtime": "Codex SDK",
            "usage": response.get("usage"),
        }
        job["result"] = response["report"]
        job.pop("error", None)
        save_job(job)
        core.append_audit_event("report_save", actor_hash="system", job_id=job_id)
    except subprocess.TimeoutExpired:
        _save_error(job_id, "Codex excedió el tiempo máximo del análisis.")
    except (OSError, RuntimeError, core.ValidationError) as error:
        _save_error(job_id, str(error))
    finally:
        with ACTIVE_JOBS_LOCK:
            ACTIVE_JOBS.discard(job_id)


def _save_error(job_id: str, message: str) -> None:
    job = load_job(job_id)
    if job:
        job["status"] = "Error"
        job["error"] = message
        save_job(job)


def schedule_codex_job(job_id: str) -> bool:
    if not codex_available():
        return False
    with ACTIVE_JOBS_LOCK:
        if job_id in ACTIVE_JOBS:
            return True
        ACTIVE_JOBS.add(job_id)
    threading.Thread(
        target=run_codex_job,
        args=(job_id,),
        daemon=True,
        name=f"codex-{job_id}",
    ).start()
    return True


class LinkAnalizerHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _check_auth(self) -> bool:
        """Verificar token de autenticación en header Authorization."""
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            return secrets.compare_digest(token, LOCAL_AUTH_TOKEN)
        return False

    def _actor_hash(self) -> str:
        auth_header = self.headers.get("Authorization", "")
        token = auth_header[7:] if auth_header.startswith("Bearer ") else None
        return core.actor_hash_from_token(token)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        
        # Endpoints que requieren autenticación
        if parsed.path.startswith("/api/"):
            if not self._check_auth():
                self.respond_json(
                    HTTPStatus.UNAUTHORIZED,
                    {"error": "Token de autenticación requerido."}
                )
                return
        
        if parsed.path == "/api/system-status":
            self.respond_json(
                HTTPStatus.OK,
                {
                    "codex": {"available": codex_available(), "runtime": "Codex SDK"},
                    "local": {
                        "available": orchestrator.local_ollama_available(),
                        "runtime": f"Ollama ({orchestrator.OLLAMA_MODEL})",
                        "provider": orchestrator.LOCAL_PROVIDER,
                    },
                    "mcp": {
                        "available": (ROOT / "scripts" / "mcp_server.mjs").exists(),
                        "transport": "stdio",
                    },
                },
            )
            return
        if parsed.path == "/api/jobs":
            _sync_jobs_dir()
            self.respond_json(HTTPStatus.OK, {"jobs": core.list_jobs()})
            return
        if parsed.path.startswith("/api/jobs/"):
            job = load_job(parsed.path.removeprefix("/api/jobs/").strip("/"))
            if not job:
                self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Solicitud no encontrada."})
                return
            self.respond_json(HTTPStatus.OK, job)
            return
        if parsed.path in {"/api/options", "/api/analysis-options"}:
            payload = {"analysis": core.as_options(ANALYSIS_OPTIONS)}
            if parsed.path == "/api/options":
                payload.update(
                    {
                        "sources": core.as_options(SOURCE_OPTIONS),
                        "connections": core.as_options(CONNECTION_OPTIONS),
                    }
                )
            else:
                payload = {"options": payload["analysis"]}
            self.respond_json(HTTPStatus.OK, payload)
            return
        super().do_GET()

    @staticmethod
    def as_options(values: dict[str, str]) -> list[dict[str, str]]:
        return core.as_options(values)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        
        # Verificar autenticación para endpoints POST
        if not self._check_auth():
            self.respond_json(
                HTTPStatus.UNAUTHORIZED,
                {"error": "Token de autenticación requerido."}
            )
            return
        
        if parsed.path.startswith("/api/jobs/") and parsed.path.endswith("/run"):
            job_id = parsed.path.removeprefix("/api/jobs/").removesuffix("/run").strip("/")
            job = load_job(job_id)
            if not job:
                self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Solicitud no encontrada."})
                return
            job["status"] = "En cola"
            save_job(job)
            core.append_audit_event("analysis_run", actor_hash=self._actor_hash(), job_id=job_id)
            scheduled = False
            if codex_available():
                scheduled = schedule_codex_job(job_id)
            elif orchestrator.local_ollama_available():
                scheduled = orchestrator.schedule_local_job(job_id, save_job, load_job, save_snapshot)
            if not scheduled:
                self.respond_json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    {"error": "No hay proveedor disponible (Codex ni local)."},
                )
                return
            self.respond_json(HTTPStatus.ACCEPTED, job)
            return
        if parsed.path.startswith("/api/jobs/") and parsed.path.endswith("/run-local"):
            job_id = parsed.path.removeprefix("/api/jobs/").removesuffix("/run-local").strip("/")
            job = load_job(job_id)
            if not job:
                self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Solicitud no encontrada."})
                return
            job["status"] = "En cola (local)"
            save_job(job)
            core.append_audit_event("analysis_run_local", actor_hash=self._actor_hash(), job_id=job_id)
            if not orchestrator.schedule_local_job(job_id, save_job, load_job, save_snapshot):
                self.respond_json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    {"error": "El proveedor local (Ollama) no está disponible."},
                )
                return
            self.respond_json(HTTPStatus.ACCEPTED, job)
            return
        if parsed.path != "/api/jobs":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length < 1 or length > 40_000:
            self.respond_json(
                HTTPStatus.BAD_REQUEST if length < 1 else HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": "La solicitud está vacía o es demasiado grande."},
            )
            return
        try:
            payload = json.loads(self.rfile.read(length))
            _sync_jobs_dir()
            job = core.create_job(
                payload,
                runtime_available=codex_available(),
                actor_hash=self._actor_hash(),
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Envía datos JSON válidos."})
            return
        except core.ValidationError as error:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        except OSError:
            self.respond_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "No se pudo guardar la solicitud."},
            )
            return

        if codex_available():
            schedule_codex_job(job["id"])
        elif orchestrator.local_ollama_available():
            orchestrator.schedule_local_job(job["id"], save_job, load_job, save_snapshot)
        self.respond_json(HTTPStatus.CREATED, job)

    def respond_json(self, status: HTTPStatus, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'")
        super().end_headers()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    print(f"LinkAnalizer disponible en http://127.0.0.1:{port}")
    print(f"Token de autenticación (usar en header Authorization: Bearer <token>):")
    print(f"{LOCAL_AUTH_TOKEN}")
    ThreadingHTTPServer(("127.0.0.1", port), LinkAnalizerHandler).serve_forever()
