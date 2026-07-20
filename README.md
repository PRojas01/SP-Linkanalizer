# SP-Linkanalizer

Aplicación local de inteligencia social conectada con Codex y expuesta como servidor MCP. Permite pegar un enlace, seleccionar varias dimensiones de análisis y conservar solicitud, evidencia, estadísticas e informe en el mismo almacén.

La extracción conserva por separado el texto literal de la publicación y de los comentarios (`raw_text`), su versión normalizada, orden, completitud, motivo de truncamiento y método de captura. Cada pieza recibe una huella SHA-256; sentimiento, temas y verificación se calculan después y nunca reemplazan la evidencia original.

La opción **Verificación de información** extrae afirmaciones factuales, las contrasta con fuentes primarias e independientes y presenta veredicto, confianza, explicación y enlaces directos. La búsqueda web se habilita únicamente para este análisis.

## Componentes

- `app.py`: servidor web y API local.
- `linkanalizer_core.py`: validación, persistencia, snapshots y estadísticas compartidas.
- `scripts/codex_runner.mjs`: ejecución de análisis desde la interfaz mediante Codex SDK.
- `scripts/mcp_server.mjs`: servidor MCP local por STDIO.
- `integrations/codex/linkanalizer/`: plugin instalable de Codex.
- `.codex/config.toml`: servidor MCP de proyecto para Codex.
- `.agents/skills/analyze-social-link/`: skill detectable por Codex desde el repositorio.
- `.claude/skills/analyze-social-link/`: skill de Claude Code.
- `.mcp.json`: configuración MCP de proyecto para Claude Code.
- `extension/`: extensión VS Code (panel lateral, compatible VS Code/Cursor/Windsurf).

## Instalación por editor

### VS Code / Cursor / Windsurf (extensión panel lateral)

```bash
cd linkAnalizer/extension
npm install
npm install -g @vscode/vsce
vsce package
code --install-extension sp-linkanalizer-0.3.0.vsix
# Cursor: cursor --install-extension sp-linkanalizer-0.3.0.vsix
# Windsurf: windsurf --install-extension sp-linkanalizer-0.3.0.vsix
```

### Claude Code

Al abrir el directorio con Claude Code, `.mcp.json` ofrece el servidor MCP del proyecto y `.claude/skills/analyze-social-link/SKILL.md` define el procedimiento. Claude solicitará aprobación para habilitar el MCP.

### Codex

Al abrir como proyecto confiable, Codex encuentra `.codex/config.toml` y la skill en `.agents/skills/analyze-social-link`. Plugin distribuible en `integrations/codex/linkanalizer`.

### opencode

Agregar en `opencode.json`:

```json
{
  "mcp": {
    "linkanalizer": {
      "command": "node",
      "args": ["scripts/mcp_server.mjs"],
      "env": {
        "LINKANALYZER_PROJECT_ROOT": ".",
        "LINKANALYZER_MCP_BEARER_TOKEN": "cambie-este-token-local"
      }
    }
  }
}
```

### ChatGPT Desktop (connectors)

Usar el MCP del proyecto: `node scripts/mcp_server.mjs`. Configurar el conector MCP en la configuración de ChatGPT Desktop apuntando a este comando.

## Inicio local

### Linux / macOS

```bash
cd linkAnalizer
npm install
python3 app.py
```

### Windows (PowerShell)

```powershell
cd "C:\Users\Estudio\Documents\New project\linkAnalizer"
npm install
python app.py
```

Abrir [http://127.0.0.1:8000](http://127.0.0.1:8000).

En Windows, los trabajos se guardan en `%LOCALAPPDATA%\LinkAnalizer\jobs`. En Linux/macOS se usa `data/jobs/`. Puede cambiarse la ubicación:

```bash
# Linux / macOS
LINKANALYZER_DATA_DIR="$HOME/.local/share/LinkAnalizer/jobs" python3 app.py

# Windows (PowerShell)
$env:LINKANALYZER_DATA_DIR="$env:LOCALAPPDATA\LinkAnalizer\jobs"; python app.py
```

## MCP

Iniciar directamente:

```bash
LINKANALYZER_MCP_BEARER_TOKEN="cambie-este-token-local" npm run mcp
```

Herramientas disponibles:

- `source_validate`
- `analysis_create`
- `job_get`
- `job_list`
- `snapshot_save`
- `statistics_compute`
- `report_save`

El MCP también publica `linkanalizer://schemas/report` y el prompt `analyze-social-conversation`. Los trabajos se leen con `job_get`, que requiere Bearer; `snapshot_save` exige texto literal y `statistics_compute` informa cobertura y completitud de la extracción.

Las herramientas MCP requieren un argumento `authorization` con formato `Bearer <LINKANALYZER_MCP_BEARER_TOKEN>`. Si el token de entorno no está configurado, el MCP falla cerrado para operaciones de herramienta.

## Compilación y entregables

Ejecutar `npm run build` para validar código y pruebas y generar en `dist/` siete paquetes independientes:

- `linkanalizer-web.zip`: servidor web, interfaz y puente con Codex.
- `linkanalizer-mcp.zip`: servidor MCP STDIO instalable por separado.
- `linkanalizer-codex-skill.zip`: skill para Codex.
- `linkanalizer-claude-skill.zip`: skill para Claude Code.
- `linkanalizer-codex-plugin.zip`: plugin completo con MCP y skill.
- `linkanalizer-claude-plugin.zip`: plugin para Claude Code.
- `linkanalizer-chatgpt.zip`: especificación OpenAPI para conector ChatGPT.

`dist/build-manifest.json` registra tamaño y SHA-256 de cada artefacto. Después de descomprimir la versión web se inicia con `python app.py` o `powershell -ExecutionPolicy Bypass -File scripts/start-web.ps1`; el MCP independiente se inicia con `node scripts/mcp_server.mjs` o `powershell -ExecutionPolicy Bypass -File scripts/start-mcp.ps1`.

## Codex

Al abrir este directorio como proyecto confiable, Codex encuentra `.codex/config.toml` y la skill de `.agents/skills/analyze-social-link`. El plugin distribuible está en `integrations/codex/linkanalizer`. La aplicación web mantiene el puente del Codex SDK para iniciar el mismo flujo desde el navegador.

## Claude Code

Al abrir este directorio con Claude Code, el archivo `.mcp.json` ofrece el servidor del proyecto y `.claude/skills/analyze-social-link/SKILL.md` define el procedimiento de análisis.

Claude solicitará aprobación antes de habilitar un MCP incluido en el proyecto.

## Facebook y otras redes

Modos permitidos:

- Sesión local supervisada ya iniciada por el usuario.
- Enlace público.
- API oficial o conector autorizado.
- Datos exportados legalmente.

SP-Linkanalizer funciona en modo de solo lectura. No solicita ni guarda contraseñas, cookies, tokens o códigos 2FA; tampoco evade CAPTCHAs o controles de acceso. La primera versión no publica, comenta, reacciona, sigue perfiles ni envía mensajes.

## Pruebas

```bash
# Linux / macOS
python3 -m unittest discover -s tests -p "test_*.py" -v
node --check scripts/mcp_server.mjs
LINKANALYZER_MCP_BEARER_TOKEN="mcp-smoke-token" LINKANALYZER_TEST_DATA_DIR="$PWD/data/mcp-smoke" npm run test:mcp

# Windows (PowerShell)
python -m unittest discover -s tests -p "test_*.py" -v
node --check scripts/mcp_server.mjs
$env:LINKANALYZER_MCP_BEARER_TOKEN="mcp-smoke-token"; $env:LINKANALYZER_TEST_DATA_DIR="$PWD\data\mcp-smoke"; npm run test:mcp
```

## Compilación y paquete final

```bash
npm run build
```

El comando compila los módulos Python, valida JavaScript, ejecuta las pruebas y crea los artefactos ZIP con su SHA-256 verificable en `dist/`.
