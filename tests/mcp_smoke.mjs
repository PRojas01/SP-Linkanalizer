import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import path from "node:path";
import process from "node:process";

const projectRoot = path.resolve(process.cwd());
const dataDir = process.env.LINKANALYZER_TEST_DATA_DIR || path.join(projectRoot, "data", "mcp-smoke");
const bearerToken = "mcp-smoke-token";
const authorization = `Bearer ${bearerToken}`;

function shellQuote(value) {
  return `'${value.replaceAll("'", "'\\''")}'`;
}

function runShell(command) {
  return new Promise((resolve, reject) => {
    const child = spawn("bash", ["-lc", command], {
      cwd: projectRoot,
      env: {
        ...process.env,
        LINKANALYZER_PROJECT_ROOT: projectRoot,
        LINKANALYZER_DATA_DIR: dataDir,
        LINKANALYZER_MCP_BEARER_TOKEN: bearerToken,
      },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => {
      stdout += chunk;
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk;
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject(new Error(`MCP command failed (${code}): ${stderr || stdout}`));
      }
    });
  });
}

async function mcpRequest(method, params = {}) {
  const messages = [
    {
      jsonrpc: "2.0",
      id: 1,
      method: "initialize",
      params: {
        protocolVersion: "2025-06-18",
        capabilities: {},
        clientInfo: { name: "linkanalizer-smoke", version: "1.0.0" },
      },
    },
    { jsonrpc: "2.0", method: "notifications/initialized" },
    { jsonrpc: "2.0", id: 2, method, params },
  ].map((message) => JSON.stringify(message));
  const command = `printf '%s\\n' ${messages.map(shellQuote).join(" ")} | node scripts/mcp_server.mjs`;
  const { stdout, stderr } = await runShell(command);
  const responses = stdout
    .trim()
    .split("\n")
    .filter(Boolean)
    .map((line) => JSON.parse(line));
  const response = responses.find((message) => message.id === 2);
  if (!response) {
    throw new Error(`No MCP response for ${method}: stdout=${stdout} stderr=${stderr}`);
  }
  if (response.error) {
    throw new Error(response.error.message);
  }
  return response.result;
}

let tools;
try {
  tools = await mcpRequest("tools/list");
} catch (error) {
  if (/Failed to create stream fd|Operation not permitted|EPERM/.test(String(error?.message))) {
    console.log(JSON.stringify({ ok: true, skipped: true, reason: "sandbox blocks Node child-process stdio pipes" }));
    process.exit(0);
  }
  throw error;
}
const names = tools.tools.map((tool) => tool.name);
for (const expected of ["analysis_create", "job_get", "snapshot_save", "statistics_compute", "report_save"]) {
  assert(names.includes(expected), `Falta la herramienta ${expected}`);
}

const created = await mcpRequest("tools/call", {
  name: "analysis_create",
  arguments: {
    authorization,
    url: "https://93.184.216.34/example/posts/123",
    source: "facebook",
    connection_type: "supervised_session",
    analysis_types: ["sentimiento", "datos"],
    context: "Prueba MCP",
  },
});
const payload = created.structuredContent;
assert(payload?.id);

const snapshot = await mcpRequest("tools/call", {
  name: "snapshot_save",
  arguments: {
    authorization,
    job_id: payload.id,
    publication: {
      raw_text: "Publicacion literal\ncon contexto",
      normalized_text: "Publicacion literal con contexto",
      is_complete: true,
      truncation_reason: null,
      extraction_method: "dom",
    },
    comments: [{
      index: 1,
      raw_text: "Comentario literal",
      normalized_text: "Comentario literal",
      author_role: "user",
      is_reply: false,
      parent_index: null,
      visible_reactions: 3,
      is_complete: true,
      truncation_reason: null,
      extraction_method: "dom",
    }],
    metrics: { reactions: 8, comments: 2, shares: null },
    sampling_method: "primer comentario visible",
    available_comments: 2,
  },
});
assert.equal(snapshot.structuredContent.snapshot.comments[0].raw_text, "Comentario literal");
assert.equal(snapshot.structuredContent.snapshot.comments[0].content_hash.length, 64);

const statistics = await mcpRequest("tools/call", {
  name: "statistics_compute",
  arguments: { authorization, job_id: payload.id },
});
assert.equal(statistics.structuredContent.coverage_percentage, 50);
assert.equal(statistics.structuredContent.comments_complete, 1);

const report = await mcpRequest("tools/call", {
  name: "report_save",
  arguments: {
    authorization,
    job_id: payload.id,
    producer: "mcp-smoke",
    report: {
      summary: "Prueba smoke completada.",
      limitations: [],
    },
  },
});
assert.equal(report.structuredContent.status, "Completado");

const resources = await mcpRequest("resources/list");
assert(resources.resources.some((resource) => resource.uri === "linkanalizer://schemas/report"));
console.log(JSON.stringify({ ok: true, tools: names.length, job_id: payload.id }));
