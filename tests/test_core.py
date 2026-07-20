import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import linkanalizer_core as core


class LinkAnalizerCoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_jobs_dir = core.JOBS_DIR
        core.JOBS_DIR = Path(self.temp_dir.name)
        self.dns_patcher = mock.patch(
            "linkanalizer_core.socket.getaddrinfo",
            return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
        )
        self.dns_patcher.start()

    def tearDown(self):
        self.dns_patcher.stop()
        core.JOBS_DIR = self.original_jobs_dir
        self.temp_dir.cleanup()

    def create_job(self):
        return core.create_job(
            {
                "url": "https://www.facebook.com/groups/example/posts/1",
                "source": "facebook",
                "connectionType": "supervised_session",
                "analysisTypes": ["sentimiento", "datos"],
                "context": "Prueba",
            }
        )

    def test_snapshot_and_statistics(self):
        job = self.create_job()
        saved = core.save_snapshot(
            job["id"],
            {
                "publication": {
                    "raw_text": "Contexto literal\nsegunda línea",
                    "normalized_text": "Contexto literal segunda línea",
                    "is_complete": True,
                    "truncation_reason": None,
                    "extraction_method": "dom",
                },
                "sampling_method": "primeros comentarios visibles",
                "available_comments": 4,
                "metrics": {"reactions": 10, "comments": 4, "shares": None},
                "comments": [
                    {
                        "index": 1,
                        "raw_text": "Excelente 😊",
                        "normalized_text": "Excelente 😊",
                        "author_role": "user",
                        "is_reply": False,
                        "parent_index": None,
                        "visible_reactions": 2,
                        "is_complete": True,
                        "truncation_reason": None,
                        "extraction_method": "dom",
                    },
                    {
                        "index": 2,
                        "raw_text": "Texto truncado…",
                        "normalized_text": "Texto truncado…",
                        "author_role": "user",
                        "is_reply": False,
                        "parent_index": None,
                        "visible_reactions": None,
                        "is_complete": False,
                        "truncation_reason": "Ver más no disponible",
                        "extraction_method": "visual",
                    },
                ],
            },
        )
        statistics = core.compute_statistics(job["id"])
        self.assertEqual(statistics["comments_total"], 2)
        self.assertEqual(statistics["comments_complete"], 1)
        self.assertEqual(statistics["comments_truncated"], 1)
        self.assertEqual(statistics["coverage_percentage"], 50.0)
        self.assertTrue(statistics["publication_complete"])
        self.assertEqual(saved["snapshot"]["comments"][0]["raw_text"], "Excelente 😊")
        self.assertEqual(len(saved["snapshot"]["publication"]["content_hash"]), 64)
        self.assertEqual(len(saved["snapshot"]["comments"][0]["content_hash"]), 64)

    def test_snapshot_rejects_credentials(self):
        job = self.create_job()
        with self.assertRaises(core.ValidationError):
            core.save_snapshot(
                job["id"],
                {
                    "publication": {"raw_text": "Texto"},
                    "comments": [],
                    "sampling_method": "visible",
                    "cookies": "secret",
                },
            )

    def test_snapshot_rejects_paraphrase_without_literal_text(self):
        job = self.create_job()
        with self.assertRaisesRegex(core.ValidationError, "raw_text"):
            core.save_snapshot(
                job["id"],
                {
                    "publication": {"summary": "Paráfrasis"},
                    "comments": [],
                    "sampling_method": "visible",
                },
            )

    def test_source_domain_warning(self):
        validation = core.validate_source_url("https://example.com/post", "facebook")
        self.assertFalse(validation["host_matches_source"])

    def test_verification_is_a_supported_analysis(self):
        self.assertEqual(
            core.ANALYSIS_OPTIONS["verificacion"],
            "Verificación de información",
        )

    def test_ssrf_rejects_localhost(self):
        """Verificar que localhost es rechazado por SSRF."""
        with self.assertRaises(core.ValidationError) as ctx:
            core.validate_source_url("http://localhost:8000/api/data", "web")
        self.assertIn("localhost", str(ctx.exception).lower())

    def test_ssrf_rejects_loopback_ip(self):
        """Verificar que 127.0.0.1 es rechazado por SSRF."""
        with self.assertRaises(core.ValidationError) as ctx:
            core.validate_source_url("http://127.0.0.1:8000/data", "web")
        self.assertIn("127.0.0.1", str(ctx.exception))

    def test_ssrf_rejects_private_ip_10(self):
        """Verificar que IPs privadas 10.x.x.x son rechazadas."""
        with self.assertRaises(core.ValidationError) as ctx:
            core.validate_source_url("http://10.0.0.1/internal", "web")
        self.assertIn("10.0.0.1", str(ctx.exception))

    def test_ssrf_rejects_private_ip_192_168(self):
        """Verificar que IPs privadas 192.168.x.x son rechazadas."""
        with self.assertRaises(core.ValidationError) as ctx:
            core.validate_source_url("http://192.168.1.1/admin", "web")
        self.assertIn("192.168.1.1", str(ctx.exception))

    def test_ssrf_rejects_private_ip_172_16(self):
        """Verificar que IPs privadas 172.16-31.x.x son rechazadas."""
        with self.assertRaises(core.ValidationError) as ctx:
            core.validate_source_url("http://172.16.0.1/private", "web")
        self.assertIn("172.16.0.1", str(ctx.exception))

    def test_ssrf_allows_public_url(self):
        """Verificar que URLs públicas son permitidas."""
        result = core.validate_source_url("https://example.com/post", "web")
        self.assertTrue(result["valid"])

    def test_is_url_safe_blocks_private(self):
        """Verificar función is_url_safe con IPs privadas."""
        result = core.is_url_safe("http://10.0.0.1/internal", "web")
        self.assertFalse(result["valid"])
        self.assertTrue(result["blocked"])

    def test_is_url_safe_allows_public(self):
        """Verificar función is_url_safe con URLs públicas."""
        result = core.is_url_safe("https://example.com", "web")
        self.assertTrue(result["valid"])
        self.assertFalse(result["blocked"])

    def test_ssrf_dns_errors_fail_closed(self):
        """Verificar que errores DNS bloquean la URL."""
        with mock.patch("linkanalizer_core.socket.getaddrinfo", side_effect=socket.gaierror()):
            with self.assertRaises(core.ValidationError) as ctx:
                core.validate_source_url("https://dns-error.example/post", "web")
        self.assertIn("fail-closed", str(ctx.exception))

    def test_create_job_writes_audit_without_raw_payload(self):
        job = core.create_job(
            {
                "url": "https://example.com/private-post",
                "source": "web",
                "connectionType": "public_url",
                "analysisTypes": ["resumen"],
                "context": "texto sensible de prueba",
            },
            actor_hash="sha256:test",
        )
        audit_path = core.audit_log_path()
        self.assertTrue(audit_path.exists())
        line = audit_path.read_text(encoding="utf-8").strip().splitlines()[-1]
        event = json.loads(line)
        self.assertEqual(event["action"], "analysis_create")
        self.assertEqual(event["actor_hash"], "sha256:test")
        self.assertEqual(event["job_id"], job["id"])
        self.assertNotIn("private-post", line)
        self.assertNotIn("texto sensible", line)


if __name__ == "__main__":
    unittest.main()
