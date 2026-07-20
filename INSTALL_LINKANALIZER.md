# Instalación de LinkAnalizer

LinkAnalizer puede integrarse en varios entornos. Esta guía cubre todas las superficies disponibles.

---

## Requisitos

- **Python 3.10+**
- **Node.js 18+** (para el servidor MCP y el plugin Codex)
- **npm** (para instalar dependencias Node.js)

---

## 1. Instalación básica (web local)

```bash
# Clonar o copiar el proyecto
cd linkAnalizer

# Dependencias Python (no hay externas, usa stdlib)
# Dependencias Node.js
npm ci

# Iniciar servidor web
python app.py
# Abrir http://localhost:8000
```

---

## 2. Plugin para Claude Code

LinkAnalizer expone un servidor MCP que Claude Code puede consumir.

### Opción A: Instalación como plugin (recomendada)

1. Copia la carpeta del proyecto a tu máquina.
2. En Claude Code, usa el comando:
   ```
   /plugin add /ruta/completa/a/linkAnalizer/.claude-plugin/plugin.json
   ```
3. Verifica que el MCP esté activo:
   ```
   /mcp status
   ```
   Deberías ver `linkanalizer` listado como servidor MCP.

### Opción B: Configuración manual (claude.json)

Agrega este bloque a tu `claude.json` (o `~/.claude/claude.json`):

```json
{
  "mcpServers": {
    "linkanalizer": {
      "type": "stdio",
      "command": "node",
      "args": ["ruta/completa/a/linkAnalizer/scripts/mcp_server.mjs"],
      "env": {
        "LINKANALYZER_PROJECT_ROOT": "ruta/completa/a/linkAnalizer",
        "LINKANALYZER_DATA_DIR": "${LOCALAPPDATA}/LinkAnalizer/jobs"
      }
    }
  }
}
```

### Opción C: Usando `.mcp.json` local

Si trabajas dentro del directorio `linkAnalizer/`, Claude Code detecta automáticamente el `.mcp.json` existente.

---

## 3. GPT Action (ChatGPT)

LinkAnalizer expone una API REST que puede usarse como GPT Action en ChatGPT.

### Configurar la GPT Action

1. Abre ChatGPT y crea o edita un GPT personalizado.
2. En la sección **Actions**, agrega:
   - **Schema**: copia el contenido de `chatgpt/openapi.yaml`
   - **Servers**: `http://localhost:8000`
3. Guarda el GPT. Asegúrate de que el servidor web de LinkAnalizer esté corriendo (`python app.py`).

### Endpoints disponibles

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/system-status` | Estado del sistema |
| GET | `/api/options` | Opciones de análisis, fuentes y conexiones |
| GET | `/api/analysis-options` | Solo opciones de análisis |
| GET | `/api/jobs` | Listar solicitudes |
| GET | `/api/jobs/{job_id}` | Consultar solicitud |
| POST | `/api/jobs` | Crear solicitud de análisis |
| POST | `/api/jobs/{job_id}/run` | Ejecutar análisis con Codex |

---

## 4. Plugin para OpenAI Codex

El directorio `integrations/codex/linkanalizer/` contiene la configuración para OpenCodex.

```bash
# Copiar la integración al proyecto Codex
cp -r integrations/codex/linkanalizer/* /ruta/codex/proyecto/
```

O usa el build para generar el ZIP:
```bash
npm run build
# El artefacto linkanalizer-codex-plugin.zip queda en dist/
```

---

## 5. Skills para agentes

LinkAnalizer incluye skills predefinidos para Claude y Codex:

- **Claude**: `.claude/skills/analyze-social-link/`
- **Codex**: `.agents/skills/analyze-social-link/`
- **Codex (plugin)**: `integrations/codex/linkanalizer/skills/`

Estos skills se auto-detectan al usar el plugin correspondiente.

---

## 6. Artefactos de build

Ejecuta `npm run build` para generar los ZIPs en `dist/`:

| Artefacto | Contenido |
|-----------|-----------|
| `linkanalizer-web.zip` | Servidor web Python + frontend |
| `linkanalizer-mcp.zip` | Servidor MCP autónomo |
| `linkanalizer-claude-skill.zip` | Skill para Claude |
| `linkanalizer-codex-skill.zip` | Skill para Codex |
| `linkanalizer-codex-plugin.zip` | Plugin completo para Codex |
| `linkanalizer-claude-plugin.zip` | Plugin completo para Claude Code |
| `linkanalizer-chatgpt.zip` | Schema OpenAPI para GPT Action |
