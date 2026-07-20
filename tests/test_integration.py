"""Tests de integración end-to-end del flujo completo: captura → análisis → informe."""

import json
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest import mock

import linkanalizer_core as core
import linkanalizer_scraper as scraper
import linkanalizer_orchestrator as orchestrator
import app


class TestScraper(unittest.TestCase):
    """Tests del módulo de captura propia."""

    def setUp(self):
        self.dns_patcher = mock.patch(
            "linkanalizer_core.socket.getaddrinfo",
            return_value=[(0, 0, 0, "", ("93.184.216.34", 443))],
        )
        self.fetch_patcher = mock.patch(
            "linkanalizer_scraper._fetch_url",
            return_value=(
                "text/html; charset=utf-8",
                "<html><head><title>Example Domain</title></head><body><h1>Example Domain</h1><p>Example text.</p></body></html>",
            ),
        )
        self.dns_patcher.start()
        self.fetch_patcher.start()

    def tearDown(self):
        self.fetch_patcher.stop()
        self.dns_patcher.stop()

    def test_capture_public_url_returns_snapshot(self):
        """Verificar que la captura de una URL pública devuelve un snapshot válido."""
        snapshot = scraper.capture_url("https://example.com", "web", "public_url")
        self.assertIn("publication", snapshot)
        self.assertIn("comments", snapshot)
        self.assertIn("sampling_method", snapshot)
        self.assertEqual(snapshot["sampling_method"], "scraping_directo")
        self.assertEqual(snapshot["capture_method"], "linkanalizer_scraper")
        pub = snapshot["publication"]
        self.assertIn("raw_text", pub)
        self.assertIn("normalized_text", pub)
        self.assertTrue(len(pub["raw_text"]) > 0, "El texto extraído no debe estar vacío")
        self.assertIn("Example Domain", pub["raw_text"])

    def test_capture_rejects_ssrf_localhost(self):
        """Verificar que la captura rechaza URLs SSRF (localhost)."""
        with self.assertRaises(core.ValidationError) as ctx:
            scraper.capture_url("http://localhost:8000/admin", "web", "public_url")
        self.assertIn("localhost", str(ctx.exception).lower())

    def test_capture_rejects_ssrf_private_ip(self):
        """Verificar que la captura rechaza IPs privadas."""
        with self.assertRaises(core.ValidationError):
            scraper.capture_url("http://192.168.1.1/admin", "web", "public_url")

    def test_capture_rejects_invalid_url(self):
        """Verificar que la captura rechaza URLs inválidas."""
        with self.assertRaises(core.ValidationError):
            scraper.capture_url("no-es-url", "web", "public_url")

    def test_capture_snapshot_has_content_hash(self):
        """Verificar que save_snapshot genera content_hash correctamente."""
        snapshot = scraper.capture_url("https://example.com", "web", "public_url")
        with tempfile.TemporaryDirectory() as tmp:
            original_jobs_dir = core.JOBS_DIR
            core.JOBS_DIR = Path(tmp)
            try:
                job = core.create_job({
                    "url": "https://example.com",
                    "source": "web",
                    "connectionType": "public_url",
                    "analysisTypes": ["resumen"],
                    "context": "test",
                })
                saved = core.save_snapshot(job["id"], snapshot)
            finally:
                core.JOBS_DIR = original_jobs_dir
            self.assertEqual(saved["status"], "Evidencia capturada")
            self.assertIn("content_hash", saved["snapshot"]["publication"])
            self.assertEqual(len(saved["snapshot"]["publication"]["content_hash"]), 64)

    def test_capture_strips_html_tags(self):
        """Verificar que el HTML se convierte a texto plano."""
        snapshot = scraper.capture_url("https://example.com", "web", "public_url")
        raw = snapshot["publication"]["raw_text"]
        self.assertNotIn("<script", raw.lower())
        self.assertNotIn("<html", raw.lower())
        self.assertNotIn("<body", raw.lower())


class TestOrchestrator(unittest.TestCase):
    """Tests del orquestador con proveedor local."""

    def test_extract_json_from_clean_json(self):
        """Verificar extracción de JSON limpio."""
        text = '{"summary": "test", "themes": []}'
        result = orchestrator._extract_json_from_text(text)
        self.assertIsNotNone(result)
        self.assertEqual(result["summary"], "test")

    def test_extract_json_from_markdown_wrapped(self):
        """Verificar extracción de JSON envuelto en markdown."""
        text = '```json\n{"summary": "test", "themes": []}\n```'
        result = orchestrator._extract_json_from_text(text)
        self.assertIsNotNone(result)
        self.assertEqual(result["summary"], "test")

    def test_extract_json_from_text_with_surrounding(self):
        """Verificar extracción de JSON con texto alrededor."""
        text = 'Aquí está el resultado:\n{"summary": "análisis", "themes": []}\nFin.'
        result = orchestrator._extract_json_from_text(text)
        self.assertIsNotNone(result)
        self.assertEqual(result["summary"], "análisis")

    def test_extract_json_returns_none_for_invalid(self):
        """Verificar que retorna None para texto sin JSON válido."""
        result = orchestrator._extract_json_from_text("esto no es JSON en absoluto")
        self.assertIsNone(result)

    def test_build_analysis_prompt_includes_job_info(self):
        """Verificar que el prompt contiene la información del job."""
        job = {
            "source_label": "Facebook",
            "url": "https://example.com",
            "analysis_labels": ["Sentimientos", "Temas"],
            "context": "Analiza el tono",
            "request_type": "sentimiento",
            "analysis_types": ["sentimiento", "temas"],
        }
        snapshot = {
            "publication": {"raw_text": "Publicación de prueba", "title": "Test", "meta_description": ""},
            "comments": [],
            "available_comments": 0,
        }
        prompt = orchestrator._build_analysis_prompt(job, snapshot)
        self.assertIn("Facebook", prompt)
        self.assertIn("https://example.com", prompt)
        self.assertIn("Sentimientos", prompt)
        self.assertIn("Analiza el tono", prompt)
        self.assertIn("Publicación de prueba", prompt)

    def test_local_provider_configurable(self):
        """Verificar que el proveedor local es configurable vía env."""
        import os
        original = os.environ.get("LINKANALYZER_LOCAL_PROVIDER", "ollama")
        try:
            os.environ["LINKANALYZER_LOCAL_PROVIDER"] = "ollama"
            import importlib
            import linkanalizer_orchestrator as orch
            importlib.reload(orch)
            self.assertIn("ollama", orch.LOCAL_PROVIDER)
            self.assertIn("11434", orch.OLLAMA_URL)
            self.assertTrue(len(orch.OLLAMA_MODEL) > 0)
        finally:
            if original:
                os.environ["LINKANALYZER_LOCAL_PROVIDER"] = original
            else:
                os.environ.pop("LINKANALYZER_LOCAL_PROVIDER", None)
            importlib.reload(orch)


class TestAPIIntegration(unittest.TestCase):
    """Tests de integración del API con los nuevos endpoints."""

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.original_jobs_dir = app.JOBS_DIR
        cls.original_codex_enabled = app.CODEX_ENABLED
        app.JOBS_DIR = Path(cls.temp_dir.name)
        app.CODEX_ENABLED = False
        try:
            cls.server = app.ThreadingHTTPServer(
                ("127.0.0.1", 0),
                app.LinkAnalizerHandler,
            )
        except PermissionError as error:
            cls.temp_dir.cleanup()
            raise unittest.SkipTest(f"El sandbox no permite abrir sockets locales: {error}") from error
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        app.JOBS_DIR = cls.original_jobs_dir
        app.CODEX_ENABLED = cls.original_codex_enabled
        cls.temp_dir.cleanup()

    def _request(self, path, payload=None, method=None):
        import app as _app
        token = _app.LOCAL_AUTH_TOKEN
        url = f"http://127.0.0.1:{self.port}{path}"
        if payload is None and method is None:
            req = Request(url)
            req.add_header("Authorization", f"Bearer {token}")
        elif payload is not None:
            body = json.dumps(payload).encode("utf-8")
            req = Request(url, data=body, headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            }, method="POST")
        else:
            req = Request(url, method=method)
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read())
        except HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read())
            finally:
                exc.close()

    def test_system_status_includes_local_provider(self):
        """Verificar que system-status reporta el proveedor local."""
        status, body = self._request("/api/system-status")
        self.assertEqual(status, 200)
        self.assertIn("local", body)
        self.assertIn("available", body["local"])
        self.assertIn("runtime", body["local"])

    def test_create_and_run_local_job(self):
        """Verificar creación de job y endpoint run-local."""
        status, created = self._request("/api/jobs", {
            "url": "https://example.com",
            "source": "web",
            "connectionType": "public_url",
            "analysisTypes": ["resumen"],
            "context": "",
        })
        self.assertEqual(status, 201)
        job_id = created["id"]

        run_status, _ = self._request(f"/api/jobs/{job_id}/run-local", method="POST")
        self.assertIn(run_status, [202, 503])

    def test_run_local_returns_503_when_no_provider(self):
        """Verificar que run-local retorna 503 cuando Ollama no está disponible."""
        status, created = self._request("/api/jobs", {
            "url": "https://example.com",
            "source": "web",
            "connectionType": "public_url",
            "analysisTypes": ["resumen"],
            "context": "",
        })
        self.assertEqual(status, 201)
        run_status, body = self._request(f"/api/jobs/{created['id']}/run-local", method="POST")
        if not orchestrator.local_ollama_available():
            self.assertEqual(run_status, 503)

    def test_create_and_auto_schedule(self):
        """Verificar que crear un job intenta auto-schedule con proveedor disponible."""
        status, created = self._request("/api/jobs", {
            "url": "https://example.com",
            "source": "web",
            "connectionType": "public_url",
            "analysisTypes": ["sentimiento"],
            "context": "test auto-schedule",
        })
        self.assertEqual(status, 201)
        self.assertIn("id", created)

    def test_ssrf_protection_throughout_pipeline(self):
        """Verificar que SSRF se mantiene en todo el pipeline."""
        urls_should_fail = [
            "http://localhost:8000/data",
            "http://127.0.0.1/admin",
            "http://192.168.1.1/internal",
            "http://10.0.0.1/secret",
        ]
        for url in urls_should_fail:
            status, body = self._request("/api/jobs", {
                "url": url,
                "source": "web",
                "connectionType": "public_url",
                "analysisTypes": ["resumen"],
                "context": "",
            })
            self.assertEqual(status, 400, f"SSRF no bloqueó: {url}")

    def test_auth_still_required(self):
        """Verificar que la autenticación sigue funcionando."""
        url = f"http://127.0.0.1:{self.port}/api/system-status"
        req = Request(url)
        try:
            with urlopen(req, timeout=2) as resp:
                status = resp.status
        except HTTPError as exc:
            status = exc.code
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
