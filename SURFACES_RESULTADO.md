# SURFACES_RESULTADO — linkAnalizer

Completado según TASK_SURFACES.md. Sin commit.

---

## Resumen

| # | Superficie | Archivo | Estado |
|---|-----------|---------|--------|
| 1 | Plugin Claude Code | `.claude-plugin/plugin.json` | Creado |
| 2 | GPT Action (ChatGPT) | `chatgpt/openapi.yaml` (OpenAPI 3.1) | Creado |
| 3 | Guía de instalación | `INSTALL_LINKANALIZER.md` | Creado |
| 4 | Build (npm run build) | `scripts/build.mjs` | Actualizado |

---

## Detalle por superficie

### 1. Plugin Claude Code (`.claude-plugin/plugin.json`)

JSON válido. Misma metadata que el plugin Codex existente (`integrations/codex/linkanalizer/.codex-plugin/plugin.json`), pero adaptado al formato de Claude Code:

- `mcpServers` inline (no referenciando `.mcp.json` externo)
- `skills` apunta a `./.claude/skills/`
- `version` tomado del `package.json` (0.3.1)

Instalación: `claude /plugin add .claude-plugin/plugin.json`

### 2. GPT Action (`chatgpt/openapi.yaml`)

OpenAPI 3.1 generado a partir de los endpoints REALES de `app.py`:

| Endpoint | Método | app.py línea |
|----------|--------|-------------|
| `/api/system-status` | GET | 138 |
| `/api/jobs` | GET | 150 |
| `/api/jobs` | POST | 198 |
| `/api/jobs/{job_id}` | GET | 154 |
| `/api/jobs/{job_id}/run` | POST | 182 |
| `/api/options` | GET | 161 |
| `/api/analysis-options` | GET | 161 |

Schema validado: todos los paths existen, `servers` apunta a `localhost:8000`.

### 3. Guía de instalación (`INSTALL_LINKANALIZER.md`)

Cubre las 6 superficies de integración:
- Web local (Python)
- Plugin Claude Code (nuevo `.claude-plugin/plugin.json`)
- GPT Action (nuevo `chatgpt/openapi.yaml`)
- Plugin OpenAI Codex (`integrations/codex/`)
- Skills para agentes
- Artefactos de build

### 4. Build (`npm run build`)

Agregados dos nuevos artefactos al array en `scripts/build.mjs`:

- `linkanalizer-claude-plugin` → empaqueta `.claude-plugin/plugin.json`
- `linkanalizer-chatgpt` → empaqueta `chatgpt/openapi.yaml`

El build acepta el nuevo Node --check.

---

## Validaciones

- ✅ `JSON` — `.claude-plugin/plugin.json` válido
- ✅ `YAML` — `chatgpt/openapi.yaml` válido (OpenAPI 3.1)
- ✅ `Node --check` — `scripts/build.mjs` sintaxis correcta
- ✅ `Endpoints` — Los 7 endpoints del OpenAPI existen en `app.py`
- ✅ `No commit` — pendiente decisión del usuario
