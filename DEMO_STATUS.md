# LinkAnalizer — Estado de la DEMO

**Fecha de verificación:** 2026-07-19T15:52 UTC  
**Generado por:** opencode (build + audit autónomo)

---

## 1. Build (`npm run build`)

**Resultado: PASS**

| Paso | Estado |
|------|--------|
| `npm install` (97 paquetes, 0 vulnerabilidades) | OK |
| Compilación Python (`app.py`, `linkanalizer_core.py`) | OK |
| Syntax check Node (`mcp_server.mjs`, `codex_runner.mjs`, `app.js`) | OK |

Genera 5 artefactos ZIP en `dist/`. El build incluye validación, tests y empaquetado en un solo comando.

---

## 2. Tests

**Resultado: 16/16 PASS + MCP smoke PASS**

### Python (unittest)
| Test | Resultado |
|------|-----------|
| `test_creates_and_persists_data_analysis_job` | PASS |
| `test_creates_facebook_supervised_session_job` | PASS |
| `test_creates_information_verification_job` | PASS |
| `test_creates_job_with_multiple_analysis_types` | PASS |
| `test_lists_all_analysis_options` | PASS |
| `test_lists_recent_jobs` | PASS |
| `test_lists_sources_and_connection_types` | PASS |
| `test_reports_codex_status_and_reads_created_job` | PASS |
| `test_rejects_invalid_url_and_unknown_option` | PASS |
| `test_rejects_non_text_context_without_crashing` | PASS |
| `test_rejects_unknown_source_or_connection` | PASS |
| `test_snapshot_and_statistics` | PASS |
| `test_snapshot_rejects_credentials` | PASS |
| `test_snapshot_rejects_paraphrase_without_literal_text` | PASS |
| `test_source_domain_warning` | PASS |
| `test_verification_is_a_supported_analysis` | PASS |

### MCP smoke (`mcp_smoke.mjs`)
- 7 herramientas detectadas (`analysis_create`, `job_get`, `snapshot_save`, `statistics_compute`, `report_save`, `source_validate`, `job_list`)
- `analysis_create` → job creado
- `snapshot_save` → evidencia guardada, content_hash generado
- `statistics_compute` → cobertura=50%, completitud verificada
- Recurso `linkanalizer://schemas/report` disponible

---

## 3. Prueba end-to-end real

**Resultado: OK**

Flujo ejecutado directamente con Python sobre un ejemplo realista (publicación de lanzamiento de producto tech con 87 comentarios, 5 analizados):

```
1. create_job(...)         → Job K3k0v35K, status=Pendiente
2. save_snapshot(...)      → 5 comentarios, cobertura=5.7%, content_hash calculado
3. compute_statistics(...) → total=5, completos=5, cobertura=5.7%
4. save_report(...)        → status=Completado, 5 secciones en informe
5. load_job(...)           → Estado final: Completado, timestamp registrado
```

La capa de dominio (validación, snapshots, estadísticas, persistencia) funciona correctamente de extremo a extremo.

---

## 4. Manifiesto SHA-256 de artefactos

**Generado por `dist/build-manifest.json` + verificado con `sha256sum`:**

| Artefacto | SHA-256 | Tamaño |
|-----------|---------|--------|
| `linkanalizer-web.zip` | `2310a9e8c6f6eaf01dcb819d019137c8d37ae15453c30f0e0b62252c1547aa44` | 34.654 bytes |
| `linkanalizer-mcp.zip` | `f94bf496050ffdcd74594e620a2fd084d1a6165195a0f427ab4d5afd1a390242` | 19.280 bytes |
| `linkanalizer-codex-skill.zip` | `12ca3da3e288c591c4fdfd755415e765da7bcc2eed4866b0e391db34404fda3c` | 2.934 bytes |
| `linkanalizer-claude-skill.zip` | `bc20c86e2d13b1a769dd68cad196e0fb58b8cf043fbeaed60a7c1400711dc80b` | 2.385 bytes |
| `linkanalizer-codex-plugin.zip` | `b654a412328945a070c76105e9364373dfe295b6830e4cfaa249ac4439ed0ea7` | 20.677 bytes |

Los hashes del manifiesto JSON coinciden al 100% con `sha256sum` del sistema.

---

## 5. Qué NO funciona / qué falta

### Crítico — flujo real URL → informe

- **El pipeline completo (URL → captura → análisis → informe) depende del Codex SDK.** `codex_runner.mjs` necesita `OPENAI_API_KEY` configurada y la librería `@openai/codex-sdk` funcional. Sin esto, la app web crea la solicitud pero no la procesa automáticamente.
- **No hay scraping propio.** LinkAnalizer no extrae contenido de URLs por sí mismo; delega a Codex (que usa su browser) o espera que el usuario/captura manual provea el snapshot.

### Medio — experiencia de distribución

- **Scripts de inicio son PowerShell-only** (`start-web.ps1`, `start-mcp.ps1`). En Linux/macOS el usuario debe ejecutar `python app.py` o `node scripts/mcp_server.mjs` manualmente. No hay `start.sh` ni `Makefile`.
- **README asume Windows** (rutas `C:\Users\...`, comandos PowerShell). Falta instrucción cross-platform.
- **Frontend web es funcional pero básico.** HTML estático + CSS + JS vanilla. Sin framework, sin responsive design, sin estados de carga/error visuales. Sirve para demo, no para producción.

### Bajo — mejoras pendientes

- **No hay rate limiting** en los endpoints API.
- **No hay autenticación** del servidor web (es localhost-only, pero en LAN podría exponerse).
- **Versión declarada inconsistente**: HTML dice `0.2`, MCP server dice `0.3.0`.
- **Tests MCP smoke dependen de `data/mcp-smoke/`** como directorio temporal; el test no lo crea automáticamente.

---

## Conclusión

**La DEMO es presentable** para un pitch de la suite: el build pasa limpio, los 16 tests + smoke MCP verifican la capa de dominio, el flujo end-to-end de datos funciona, y hay 5 artefactos ZIP con SHA-256 verificable listos para distribuir.

**Lo que no se puede demostrar sin Codex:** el flujo automatizado de URL a informe. Para la demo se puede mostrar el flujo manual (crear solicitud → inyectar snapshot → generar informe) que prueba el modelo de datos completo.

**Para estabilizar antes de producción:**
1. Configurar Codex SDK con API key válida y probar el flujo completo
2. Agregar scripts de inicio cross-platform (bash + PowerShell)
3. Actualizar README con instrucciones para Linux/macOS
4. Unificar numeración de versión
