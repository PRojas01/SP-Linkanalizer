# Changelog

Todas las notas de SP-Linkanalizer se documentan aquí. El formato se basa en [Keep a Changelog](https://keepachangelog.com/es/1.1.0/).

## [0.3.1] - 2026-07-20

### Corregido

- `LINKANALYZER_OLLAMA_URL`/`LINKANALYZER_OLLAMA_MODEL` ya no usan como valor por defecto la IP/modelo de un cluster de desarrollo específico (`192.168.18.100`, `redia-fast`) — ahora apuntan al Ollama local estándar (`127.0.0.1:11434`, `llama3.2`). El valor anterior rompía la instalación de cualquier usuario real y colgaba el chequeo de disponibilidad en CI.
- Timeout del chequeo de disponibilidad de Ollama reducido a 2s para fallar rápido cuando no hay proveedor.

## [0.3.0] - 2026-07-20

### Añadido

- Release GA con captura propia, orquestador local Ollama/Codex opcional, artefactos web/MCP/Codex/Claude/ChatGPT y extensión VS Code.
- Auditoría JSONL para operaciones de escritura (`analysis_create`, `snapshot_save`, `statistics_compute`, `report_save`) con actor hasheado y sin payload sensible.
- Token Bearer obligatorio en herramientas MCP mediante `LINKANALYZER_MCP_BEARER_TOKEN`.

### Seguridad

- SSRF fail-closed en Python y MCP: errores DNS o dominios sin resolución bloquean la URL.
- Bearer token requerido para endpoints API locales y herramientas MCP.
- Persistencia local con permisos restrictivos para trabajos y audit log.

## [0.2.0] - 2026-07-19

### Añadido

- Extensión VS Code con panel lateral (Activity Bar)
- WebviewViewProvider con dashboard de análisis
- Comandos: nuevo análisis, listar análisis, iniciar/detener servidor MCP
- Formulario de creación de análisis con todas las opciones de fuente, conexión y tipos de análisis
- Consulta de trabajos recientes con token de autenticación
- Configuración de projectRoot, serverPort y autoStart
- Compatibilidad con VS Code, Cursor y Windsurf
- Integración con el servidor MCP STDIO del proyecto
- Mitigaciones de seguridad: solo 127.0.0.1, token Bearer, sin persistencia de credenciales
