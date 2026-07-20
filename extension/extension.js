const vscode = require("vscode");
const path = require("path");
const { spawn } = require("child_process");
const http = require("http");

let mcpProcess = null;
let webviewProvider = null;

function getProjectRoot() {
  const config = vscode.workspace.getConfiguration("linkanalizer");
  return config.get("projectRoot", "${workspaceFolder}");
}

function resolveProjectRoot() {
  const raw = getProjectRoot();
  if (raw.startsWith("${workspaceFolder}")) {
    const folders = vscode.workspace.workspaceFolders;
    if (!folders || folders.length === 0) return null;
    return raw.replace("${workspaceFolder}", folders[0].uri.fsPath);
  }
  return raw;
}

function getServerPort() {
  return vscode.workspace.getConfiguration("linkanalizer").get("serverPort", 8000);
}

function apiRequest(path, token, method = "GET", body = null) {
  return new Promise((resolve, reject) => {
    const port = getServerPort();
    const options = {
      hostname: "127.0.0.1",
      port,
      path,
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      timeout: 10000,
    };
    const req = http.request(options, (res) => {
      let data = "";
      res.on("data", (chunk) => (data += chunk));
      res.on("end", () => {
        try {
          resolve({ status: res.statusCode, body: JSON.parse(data) });
        } catch {
          resolve({ status: res.statusCode, body: data });
        }
      });
    });
    req.on("error", reject);
    req.on("timeout", () => { req.destroy(); reject(new Error("Timeout")); });
    if (body) req.write(JSON.stringify(body));
    req.end();
  });
}

class LinkAnalizerWebviewProvider {
  constructor(extensionUri) {
    this.extensionUri = extensionUri;
    this._view = undefined;
  }

  resolveWebviewView(webviewView) {
    this._view = webviewView;
    webviewView.webview.options = {
      enableScripts: true,
      localResourceRoots: [this.extensionUri],
    };
    webviewView.webview.html = this._getHtml();

    webviewView.webview.onDidReceiveMessage(async (message) => {
      switch (message.command) {
        case "newAnalysis":
          vscode.commands.executeCommand("linkanalizer.newAnalysis");
          break;
        case "listJobs":
          vscode.commands.executeCommand("linkanalizer.listJobs");
          break;
        case "startServer":
          vscode.commands.executeCommand("linkanalizer.startServer");
          break;
        case "stopServer":
          vscode.commands.executeCommand("linkanalizer.stopServer");
          break;
        case "queryJobs":
          await this._queryJobs(message.token);
          break;
      }
    });
  }

  async _queryJobs(token) {
    try {
      const result = await apiRequest("/api/jobs", token);
      this._view?.webview.postMessage({ command: "jobsResult", data: result.body });
    } catch (err) {
      this._view?.webview.postMessage({ command: "jobsResult", error: err.message });
    }
  }

  _getHtml() {
    return `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>
    body { font-family: var(--vscode-font-family); color: var(--vscode-foreground); padding: 12px; }
    h2 { margin-top: 0; }
    .status { padding: 8px; border-radius: 4px; margin-bottom: 12px; font-size: 13px; }
    .status.ok { background: var(--vscode-terminal-ansiGreen); color: #000; }
    .status.off { background: var(--vscode-terminal-ansiRed); color: #fff; }
    .status.unknown { background: var(--vscode-terminal-ansiYellow); color: #000; }
    button {
      display: block; width: 100%; padding: 8px; margin: 6px 0;
      background: var(--vscode-button-background); color: var(--vscode-button-foreground);
      border: none; border-radius: 4px; cursor: pointer; text-align: left; font-size: 13px;
    }
    button:hover { background: var(--vscode-button-hoverBackground); }
    .section { margin-top: 16px; }
    .section h3 { margin: 0 0 6px; font-size: 14px; }
    .jobs-list { max-height: 300px; overflow-y: auto; font-size: 12px; }
    .job-item { padding: 6px; border-bottom: 1px solid var(--vscode-widget-border); }
    .job-item strong { color: var(--vscode-textLink-foreground); }
    .label { color: var(--vscode-descriptionForeground); font-size: 11px; }
    #tokenInput {
      width: 100%; padding: 6px; margin: 4px 0; box-sizing: border-box;
      background: var(--vscode-input-background); color: var(--vscode-input-foreground);
      border: 1px solid var(--vscode-input-border); border-radius: 4px;
    }
    .note { font-size: 11px; color: var(--vscode-descriptionForeground); margin-top: 4px; }
  </style>
</head>
<body>
  <h2>LinkAnalizer</h2>
  <div id="status" class="status unknown">Estado: verificando...</div>

  <div class="section">
    <h3>Acciones</h3>
    <button onclick="send('newAnalysis')">Nuevo análisis social</button>
    <button onclick="send('listJobs')">Listar análisis recientes</button>
    <button onclick="send('startServer')">Iniciar servidor MCP</button>
    <button onclick="send('stopServer')">Detener servidor MCP</button>
  </div>

  <div class="section">
    <h3>Trabajos recientes</h3>
    <label for="tokenInput">Token de autenticación:</label>
    <input id="tokenInput" type="password" placeholder="Bearer token del servidor" />
    <p class="note">El token se muestra en la consola al iniciar el servidor web.</p>
    <button onclick="queryJobs()">Actualizar lista</button>
    <div id="jobsList" class="jobs-list"></div>
  </div>

  <script>
    const vscode = acquireVsCodeApi();
    function send(cmd) { vscode.postMessage({ command: cmd }); }
    function queryJobs() {
      const token = document.getElementById('tokenInput').value;
      vscode.postMessage({ command: 'queryJobs', token });
    }
    window.addEventListener('message', (event) => {
      const msg = event.data;
      if (msg.command === 'jobsResult') {
        const el = document.getElementById('jobsList');
        if (msg.error) {
          el.innerHTML = '<p style="color:var(--vscode-terminal-ansiRed)">Error: ' + msg.error + '</p>';
          return;
        }
        const jobs = msg.data?.jobs || [];
        if (!jobs.length) { el.innerHTML = '<p>No hay análisis registrados.</p>'; return; }
        el.innerHTML = jobs.map(j =>
          '<div class="job-item"><strong>' + (j.id || '?') + '</strong> ' +
          '<span class="label">' + (j.status || '') + ' — ' + (j.source_label || '') + '</span></div>'
        ).join('');
      }
    });
    function setStatus(text, cls) {
      const el = document.getElementById('status');
      el.textContent = text;
      el.className = 'status ' + cls;
    }
  </script>
</body>
</html>`;
  }
}

function activate(context) {
  const projectRoot = resolveProjectRoot();

  webviewProvider = new LinkAnalizerWebviewProvider(context.extensionUri);
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("linkanalizer.dashboard", webviewProvider)
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("linkanalizer.dashboard.focus", () => {
      vscode.commands.executeCommand("linkanalizer.dashboard.focus");
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("linkanalizer.newAnalysis", () => {
      const panel = vscode.window.createWebviewPanel(
        "linkanalizerNewAnalysis",
        "Nuevo análisis — LinkAnalizer",
        vscode.ViewColumn.One,
        { enableScripts: true }
      );
      panel.webview.html = _getNewAnalysisHtml();
      panel.webview.onDidReceiveMessage(async (message) => {
        if (message.command === "createJob") {
          try {
            const token = message.token;
            const result = await apiRequest("/api/jobs", token, "POST", message.payload);
            if (result.status === 201) {
              vscode.window.showInformationMessage(`Análisis creado: ${result.body.id}`);
              panel.dispose();
            } else {
              vscode.window.showErrorMessage(`Error: ${result.body?.error || result.status}`);
            }
          } catch (err) {
            vscode.window.showErrorMessage(`Error de conexión: ${err.message}`);
          }
        }
      });
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("linkanalizer.listJobs", async () => {
      try {
        const token = await vscode.window.showInputBox({
          prompt: "Token de autenticación del servidor",
          password: true,
          placeHolder: "Bearer token",
        });
        if (!token) return;
        const result = await apiRequest("/api/jobs", token);
        if (result.status === 200) {
          const jobs = result.body.jobs || [];
          if (jobs.length === 0) {
            vscode.window.showInformationMessage("No hay análisis registrados.");
            return;
          }
          const items = jobs.map((j) => ({
            label: j.id,
            description: j.status,
            detail: `${j.source_label} — ${(j.analysis_labels || []).join(", ")}`,
          }));
          const selected = await vscode.window.showQuickPick(items, {
            placeHolder: "Selecciona un análisis para ver detalles",
          });
          if (selected) {
            const job = jobs.find((j) => j.id === selected.label);
            if (job) {
              const doc = await vscode.workspace.openTextDocument({
                content: JSON.stringify(job, null, 2),
                language: "json",
              });
              vscode.window.showTextDocument(doc);
            }
          }
        } else {
          vscode.window.showErrorMessage(`Error: ${result.body?.error || result.status}`);
        }
      } catch (err) {
        vscode.window.showErrorMessage(`Error de conexión: ${err.message}`);
      }
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("linkanalizer.startServer", () => {
      if (mcpProcess) {
        vscode.window.showWarningMessage("El servidor MCP ya está en ejecución.");
        return;
      }
      const mcpPath = path.join(projectRoot, "scripts", "mcp_server.mjs");
      mcpProcess = spawn("node", [mcpPath], {
        cwd: projectRoot,
        env: { ...process.env, LINKANALYZER_PROJECT_ROOT: projectRoot },
        stdio: ["pipe", "pipe", "pipe"],
      });
      mcpProcess.stdout?.on("data", (data) => {
        const outputChannel = _getOutputChannel();
        outputChannel.appendLine(`[MCP] ${data.toString().trim()}`);
      });
      mcpProcess.stderr?.on("data", (data) => {
        const outputChannel = _getOutputChannel();
        outputChannel.appendLine(`[MCP] ${data.toString().trim()}`);
      });
      mcpProcess.on("exit", (code) => {
        mcpProcess = null;
        const outputChannel = _getOutputChannel();
        outputChannel.appendLine(`[MCP] Servidor terminó con código ${code}`);
      });
      vscode.window.showInformationMessage("Servidor MCP iniciado.");
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("linkanalizer.stopServer", () => {
      if (!mcpProcess) {
        vscode.window.showWarningMessage("No hay servidor MCP en ejecución.");
        return;
      }
      mcpProcess.kill();
      mcpProcess = null;
      vscode.window.showInformationMessage("Servidor MCP detenido.");
    })
  );

  if (vscode.workspace.getConfiguration("linkanalizer").get("autoStart", false)) {
    vscode.commands.executeCommand("linkanalizer.startServer");
  }
}

let _outputChannel;
function _getOutputChannel() {
  if (!_outputChannel) {
    _outputChannel = vscode.window.createOutputChannel("LinkAnalizer");
  }
  return _outputChannel;
}

function _getNewAnalysisHtml() {
  return `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <style>
    body { font-family: var(--vscode-font-family); color: var(--vscode-foreground); padding: 16px; }
    h2 { margin-top: 0; }
    label { display: block; margin: 10px 0 4px; font-weight: bold; font-size: 13px; }
    input, select, textarea {
      width: 100%; padding: 6px; box-sizing: border-box;
      background: var(--vscode-input-background); color: var(--vscode-input-foreground);
      border: 1px solid var(--vscode-input-border); border-radius: 4px;
    }
    textarea { min-height: 80px; resize: vertical; }
    .checkbox-group label { display: inline; font-weight: normal; margin-right: 12px; }
    .actions { margin-top: 16px; display: flex; gap: 8px; }
    button {
      padding: 8px 16px; border: none; border-radius: 4px; cursor: pointer; font-size: 13px;
    }
    .btn-primary { background: var(--vscode-button-background); color: var(--vscode-button-foreground); }
    .btn-secondary { background: var(--vscode-button-secondaryBackground); color: var(--vscode-button-secondaryForeground); }
  </style>
</head>
<body>
  <h2>Nuevo análisis social</h2>
  <label for="token">Token de autenticación</label>
  <input id="token" type="password" placeholder="Bearer token" />

  <label for="url">URL de la publicación</label>
  <input id="url" type="url" placeholder="https://www.facebook.com/..." />

  <label for="source">Red social / fuente</label>
  <select id="source">
    <option value="facebook">Facebook</option>
    <option value="instagram">Instagram</option>
    <option value="tiktok">TikTok</option>
    <option value="youtube">YouTube</option>
    <option value="x">X / Twitter</option>
    <option value="linkedin">LinkedIn</option>
    <option value="reddit">Reddit</option>
    <option value="web">Sitio web o blog</option>
    <option value="marketplace">Marketplace</option>
    <option value="otro">Otra fuente</option>
  </select>

  <label for="connection">Método de conexión</label>
  <select id="connection">
    <option value="public_url">Enlace público</option>
    <option value="supervised_session">Sesión local supervisada</option>
    <option value="official_api">API oficial / conector</option>
    <option value="exported_data">Datos exportados</option>
  </select>

  <label>Tipos de análisis</label>
  <div class="checkbox-group">
    <label><input type="checkbox" value="resumen" checked /> Resumen ejecutivo</label>
    <label><input type="checkbox" value="datos" /> Datos y métricas</label>
    <label><input type="checkbox" value="sentimiento" /> Sentimientos</label>
    <label><input type="checkbox" value="temas" /> Temas y tendencias</label>
    <label><input type="checkbox" value="engagement" /> Interacción y rendimiento</label>
    <label><input type="checkbox" value="audiencia" /> Perfil de audiencia</label>
    <label><input type="checkbox" value="preguntas" /> Preguntas sin responder</label>
    <label><input type="checkbox" value="intencion" /> Intención y oportunidades</label>
    <label><input type="checkbox" value="moderacion" /> Riesgos y moderación</label>
    <label><input type="checkbox" value="recomendaciones" /> Recomendaciones</label>
    <label><input type="checkbox" value="verificacion" /> Verificación de información</label>
  </div>

  <label for="context">Contexto (opcional, máx. 2000 caracteres)</label>
  <textarea id="context" maxlength="2000" placeholder="Describe el contexto del análisis..."></textarea>

  <div class="actions">
    <button class="btn-primary" onclick="submit()">Crear análisis</button>
    <button class="btn-secondary" onclick="cancel()">Cancelar</button>
  </div>

  <script>
    const vscode = acquireVsCodeApi();
    function submit() {
      const url = document.getElementById('url').value;
      const token = document.getElementById('token').value;
      const source = document.getElementById('source').value;
      const connectionType = document.getElementById('connection').value;
      const contextVal = document.getElementById('context').value;
      const types = [...document.querySelectorAll('.checkbox-group input:checked')].map(c => c.value);
      if (!url || !types.length) {
        alert('URL y al menos un tipo de análisis son requeridos.');
        return;
      }
      vscode.postMessage({
        command: 'createJob',
        token,
        payload: { url, source, connectionType, analysisTypes: types, context: contextVal }
      });
    }
    function cancel() { vscode.postMessage({ command: 'cancel' }); }
  </script>
</body>
</html>`;
}

function deactivate() {
  if (mcpProcess) {
    mcpProcess.kill();
    mcpProcess = null;
  }
}

module.exports = { activate, deactivate };
