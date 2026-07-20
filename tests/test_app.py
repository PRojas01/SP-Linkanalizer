import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app
import linkanalizer_core as core
import linkanalizer_orchestrator as orchestrator


class LinkAnalizerApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.original_jobs_dir = app.JOBS_DIR
        cls.original_codex_enabled = app.CODEX_ENABLED
        cls.original_local_provider = orchestrator.LOCAL_PROVIDER
        app.JOBS_DIR = Path(cls.temp_dir.name)
        app.CODEX_ENABLED = False
        orchestrator.LOCAL_PROVIDER = "none"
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
        orchestrator.LOCAL_PROVIDER = cls.original_local_provider
        cls.temp_dir.cleanup()

    def request(self, path, payload=None):
        import app
        token = app.LOCAL_AUTH_TOKEN
        url = f"http://127.0.0.1:{self.port}{path}"
        if payload is None:
            request = Request(url)
            request.add_header("Authorization", f"Bearer {token}")
        else:
            body = json.dumps(payload).encode("utf-8")
            request = Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {token}",
                },
                method="POST",
            )
        try:
            with urlopen(request, timeout=2) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()

    def test_lists_all_analysis_options(self):
        status, body = self.request("/api/analysis-options")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["options"]), 11)
        self.assertIn(
            {"value": "sentimiento", "label": "Sentimientos"},
            body["options"],
        )

    def test_lists_sources_and_connection_types(self):
        status, body = self.request("/api/options")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["sources"]), 10)
        self.assertEqual(len(body["connections"]), 4)
        self.assertIn(
            {"value": "instagram", "label": "Instagram"},
            body["sources"],
        )

    def test_reports_codex_status_and_reads_created_job(self):
        status, system = self.request("/api/system-status")
        self.assertEqual(status, 200)
        self.assertFalse(system["codex"]["available"])

        created_status, created = self.request(
            "/api/jobs",
            {
                "url": "https://example.com/post",
                "source": "web",
                "connectionType": "public_url",
                "requestType": "resumen",
                "context": "",
            },
        )
        read_status, stored = self.request(f"/api/jobs/{created['id']}")
        self.assertEqual(created_status, 201)
        self.assertEqual(read_status, 200)
        self.assertEqual(stored["id"], created["id"])

    def test_creates_and_persists_data_analysis_job(self):
        status, body = self.request(
            "/api/jobs",
            {
                "url": "https://example.com/publicacion/123",
                "source": "instagram",
                "connectionType": "official_api",
                "requestType": "datos",
                "context": "Comparar las métricas principales.",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["request_label"], "Datos y métricas")
        self.assertEqual(body["source_label"], "Instagram")
        self.assertEqual(body["connection_label"], "API oficial / conector")
        saved = Path(self.temp_dir.name, f"{body['id']}.json")
        self.assertTrue(saved.exists())
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["status"], "Pendiente")

    def test_create_job_audits_bearer_actor_without_raw_token(self):
        status, body = self.request(
            "/api/jobs",
            {
                "url": "https://example.com/audit-check",
                "source": "web",
                "connectionType": "public_url",
                "requestType": "resumen",
                "context": "no registrar esto",
            },
        )
        self.assertEqual(status, 201)
        audit_path = Path(self.temp_dir.name, "audit.jsonl")
        self.assertTrue(audit_path.exists())
        line = audit_path.read_text(encoding="utf-8").strip().splitlines()[-1]
        event = json.loads(line)
        self.assertEqual(event["action"], "analysis_create")
        self.assertEqual(event["job_id"], body["id"])
        self.assertEqual(event["actor_hash"], core.actor_hash_from_token(app.LOCAL_AUTH_TOKEN))
        self.assertNotIn(app.LOCAL_AUTH_TOKEN, line)
        self.assertNotIn("audit-check", line)
        self.assertNotIn("no registrar esto", line)

    def test_creates_facebook_supervised_session_job(self):
        status, body = self.request(
            "/api/jobs",
            {
                "url": "https://www.facebook.com/example/posts/123",
                "source": "facebook",
                "connectionType": "supervised_session",
                "requestType": "sentimiento",
                "context": "Analiza las reacciones y comentarios visibles.",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["source_label"], "Facebook")
        self.assertEqual(body["connection_label"], "Sesión local supervisada")
        self.assertEqual(body["request_label"], "Sentimientos")
        saved = Path(self.temp_dir.name, f"{body['id']}.json")
        persisted = json.loads(saved.read_text(encoding="utf-8"))
        self.assertEqual(persisted["source"], "facebook")
        self.assertEqual(persisted["connection_type"], "supervised_session")

    def test_rejects_invalid_url_and_unknown_option(self):
        invalid_url_status, _ = self.request(
            "/api/jobs",
            {
                "url": "no-es-url",
                "source": "web",
                "connectionType": "public_url",
                "requestType": "resumen",
                "context": "",
            },
        )
        invalid_option_status, _ = self.request(
            "/api/jobs",
            {
                "url": "https://example.com",
                "source": "web",
                "connectionType": "public_url",
                "requestType": "inventado",
                "context": "",
            },
        )
        self.assertEqual(invalid_url_status, 400)
        self.assertEqual(invalid_option_status, 400)

    def test_rejects_non_text_context_without_crashing(self):
        status, body = self.request(
            "/api/jobs",
            {
                "url": "https://example.com",
                "source": "facebook",
                "connectionType": "supervised_session",
                "requestType": "sentimiento",
                "context": 42,
            },
        )
        self.assertEqual(status, 400)
        self.assertIn("contexto", body["error"].lower())

    def test_rejects_unknown_source_or_connection(self):
        unknown_source, _ = self.request(
            "/api/jobs",
            {
                "url": "https://example.com",
                "source": "desconocida",
                "connectionType": "public_url",
                "requestType": "resumen",
                "context": "",
            },
        )
        unknown_connection, _ = self.request(
            "/api/jobs",
            {
                "url": "https://example.com",
                "source": "otro",
                "connectionType": "password",
                "requestType": "resumen",
                "context": "",
            },
        )
        self.assertEqual(unknown_source, 400)
        self.assertEqual(unknown_connection, 400)

    def test_creates_job_with_multiple_analysis_types(self):
        status, body = self.request(
            "/api/jobs",
            {
                "url": "https://www.facebook.com/example/posts/123",
                "source": "facebook",
                "connectionType": "supervised_session",
                "analysisTypes": ["sentimiento", "datos", "temas"],
                "context": "Relaciona los comentarios con la publicación.",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["analysis_types"], ["sentimiento", "datos", "temas"])
        self.assertEqual(len(body["analysis_labels"]), 3)

    def test_lists_recent_jobs(self):
        status, body = self.request("/api/jobs")
        self.assertEqual(status, 200)
        self.assertIn("jobs", body)

    def test_creates_information_verification_job(self):
        status, body = self.request(
            "/api/jobs",
            {
                "url": "https://example.com/afirmacion",
                "source": "web",
                "connectionType": "public_url",
                "analysisTypes": ["verificacion", "resumen"],
                "context": "Confirma las cifras con fuentes primarias.",
            },
        )
        self.assertEqual(status, 201)
        self.assertIn("verificacion", body["analysis_types"])
        self.assertIn("Verificación de información", body["analysis_labels"])
        self.assertTrue(body["verification_policy"]["requested"])
        self.assertEqual(body["verification_policy"]["preferred_independent_sources"], 2)

    def test_auth_required_for_api_endpoints(self):
        """Verificar que los endpoints requieren autenticación."""
        # Sin token - debe fallar
        url = f"http://127.0.0.1:{self.port}/api/jobs"
        request = Request(url)
        try:
            with urlopen(request, timeout=2) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        self.assertEqual(status, 401)

    def test_auth_with_valid_token(self):
        """Verificar que con token válido funciona."""
        import app
        token = app.LOCAL_AUTH_TOKEN
        url = f"http://127.0.0.1:{self.port}/api/jobs"
        request = Request(url)
        request.add_header("Authorization", f"Bearer {token}")
        try:
            with urlopen(request, timeout=2) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        self.assertEqual(status, 200)

    def test_auth_with_invalid_token(self):
        """Verificar que con token inválido falla."""
        url = f"http://127.0.0.1:{self.port}/api/jobs"
        request = Request(url)
        request.add_header("Authorization", "Bearer invalid_token_12345")
        try:
            with urlopen(request, timeout=2) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        self.assertEqual(status, 401)

    def test_ssrf_rejects_localhost_via_api(self):
        """Verificar que el API rechaza URLs con localhost."""
        import app
        token = app.LOCAL_AUTH_TOKEN
        status, body = self.request_with_token(
            token,
            "/api/jobs",
            {
                "url": "http://localhost:8000/api/data",
                "source": "web",
                "connectionType": "public_url",
                "requestType": "resumen",
                "context": "",
            },
        )
        self.assertEqual(status, 400)
        self.assertIn("localhost", body["error"].lower())

    def test_ssrf_rejects_private_ip_via_api(self):
        """Verificar que el API rechaza IPs privadas."""
        import app
        token = app.LOCAL_AUTH_TOKEN
        status, body = self.request_with_token(
            token,
            "/api/jobs",
            {
                "url": "http://192.168.1.1/admin",
                "source": "web",
                "connectionType": "public_url",
                "requestType": "resumen",
                "context": "",
            },
        )
        self.assertEqual(status, 400)
        self.assertIn("192.168.1.1", body["error"])

    def request_with_token(self, token, path, payload=None):
        """Helper para requests con token de autenticación."""
        url = f"http://127.0.0.1:{self.port}{path}"
        if payload is None:
            request = Request(url)
        else:
            body = json.dumps(payload).encode("utf-8")
            request = Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {token}",
                },
                method="POST",
            )
        try:
            with urlopen(request, timeout=2) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()


if __name__ == "__main__":
    unittest.main()
