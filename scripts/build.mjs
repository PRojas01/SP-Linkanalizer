#!/usr/bin/env node
// Build multiplataforma (Node.js) — reemplaza a scripts/build.ps1, que dependía de PowerShell
// y por eso no podía correr en Linux/macOS. Misma secuencia de pasos y mismos artefactos.

import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { deflateRawSync } from "node:zlib";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const distDir = path.join(projectRoot, "dist");
const stagingRoot = path.join(distDir, ".staging");

function run(cmd, args, opts = {}) {
  execFileSync(cmd, args, { stdio: "inherit", cwd: projectRoot, ...opts });
}

function pythonBin() {
  for (const candidate of ["python3", "python"]) {
    try {
      execFileSync(candidate, ["--version"], { stdio: "ignore" });
      return candidate;
    } catch {
      // probar el siguiente
    }
  }
  throw new Error("No se encontró un intérprete Python (python3/python) en PATH.");
}

function copyRecursive(src, dest) {
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.cpSync(src, dest, { recursive: true });
}

// --- Escritor de ZIP mínimo (store + deflate), sin dependencias externas ---
const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buf) {
  let crc = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    crc = CRC_TABLE[(crc ^ buf[i]) & 0xff] ^ (crc >>> 8);
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function dosDateTime(date) {
  const dosTime =
    ((date.getHours() & 0x1f) << 11) | ((date.getMinutes() & 0x3f) << 5) | ((date.getSeconds() >> 1) & 0x1f);
  const dosDate =
    (((date.getFullYear() - 1980) & 0x7f) << 9) | (((date.getMonth() + 1) & 0xf) << 5) | (date.getDate() & 0x1f);
  return { dosTime, dosDate };
}

function listFilesRecursive(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...listFilesRecursive(full));
    else if (entry.isFile()) out.push(full);
  }
  return out;
}

function createZip(stageDir, archivePath) {
  const files = listFilesRecursive(stageDir).sort();
  const localChunks = [];
  const centralChunks = [];
  let offset = 0;
  const now = new Date();
  const { dosTime, dosDate } = dosDateTime(now);

  for (const file of files) {
    const relName = path.relative(stageDir, file).split(path.sep).join("/");
    const nameBuf = Buffer.from(relName, "utf8");
    const data = fs.readFileSync(file);
    const crc = crc32(data);
    const compressed = deflateRawSync(data);
    const useDeflate = compressed.length < data.length;
    const payload = useDeflate ? compressed : data;
    const method = useDeflate ? 8 : 0;

    const localHeader = Buffer.alloc(30);
    localHeader.writeUInt32LE(0x04034b50, 0);
    localHeader.writeUInt16LE(20, 4);
    localHeader.writeUInt16LE(0x0800, 6); // bit 11: nombres UTF-8
    localHeader.writeUInt16LE(method, 8);
    localHeader.writeUInt16LE(dosTime, 10);
    localHeader.writeUInt16LE(dosDate, 12);
    localHeader.writeUInt32LE(crc, 14);
    localHeader.writeUInt32LE(payload.length, 18);
    localHeader.writeUInt32LE(data.length, 22);
    localHeader.writeUInt16LE(nameBuf.length, 26);
    localHeader.writeUInt16LE(0, 28);

    localChunks.push(localHeader, nameBuf, payload);

    const centralHeader = Buffer.alloc(46);
    centralHeader.writeUInt32LE(0x02014b50, 0);
    centralHeader.writeUInt16LE(20, 4);
    centralHeader.writeUInt16LE(20, 6);
    centralHeader.writeUInt16LE(0x0800, 8);
    centralHeader.writeUInt16LE(method, 10);
    centralHeader.writeUInt16LE(dosTime, 12);
    centralHeader.writeUInt16LE(dosDate, 14);
    centralHeader.writeUInt32LE(crc, 16);
    centralHeader.writeUInt32LE(payload.length, 20);
    centralHeader.writeUInt32LE(data.length, 24);
    centralHeader.writeUInt16LE(nameBuf.length, 28);
    centralHeader.writeUInt16LE(0, 30);
    centralHeader.writeUInt16LE(0, 32);
    centralHeader.writeUInt16LE(0, 34);
    centralHeader.writeUInt16LE(0, 36);
    centralHeader.writeUInt32LE(0, 38);
    centralHeader.writeUInt32LE(offset, 42);

    centralChunks.push(centralHeader, nameBuf);
    offset += localHeader.length + nameBuf.length + payload.length;
  }

  const centralStart = offset;
  const centralBuf = Buffer.concat(centralChunks);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(0, 4);
  eocd.writeUInt16LE(0, 6);
  eocd.writeUInt16LE(files.length, 8);
  eocd.writeUInt16LE(files.length, 10);
  eocd.writeUInt32LE(centralBuf.length, 12);
  eocd.writeUInt32LE(centralStart, 16);
  eocd.writeUInt16LE(0, 20);

  fs.writeFileSync(archivePath, Buffer.concat([...localChunks, centralBuf, eocd]));
}

function newArtifact(name, specs) {
  const stage = path.join(stagingRoot, name);
  const archive = path.join(distDir, `${name}.zip`);
  fs.mkdirSync(stage, { recursive: true });

  for (const spec of specs) {
    const [rel, destRel] = spec.split("=>");
    const source = path.join(projectRoot, rel);
    const destination = path.join(stage, destRel ?? rel);
    if (!fs.existsSync(source)) {
      throw new Error(`No existe el recurso requerido para ${name}: ${rel}`);
    }
    copyRecursive(source, destination);
  }

  if (fs.existsSync(archive)) fs.rmSync(archive);
  createZip(stage, archive);

  const bytes = fs.statSync(archive).size;
  const sha256 = createHash("sha256").update(fs.readFileSync(archive)).digest("hex");
  return { name, artifact: archive, sha256, bytes };
}

// --- Pasos de validación (equivalentes a build.ps1) ---
const py = pythonBin();

run(py, [
  "-c",
  `from pathlib import Path
files = [Path(r"${path.join(projectRoot, "app.py")}"), Path(r"${path.join(projectRoot, "linkanalizer_core.py")}")]
[compile(p.read_text(encoding="utf-8"), str(p), "exec") for p in files]`,
]);

run("node", ["--check", path.join(projectRoot, "scripts", "mcp_server.mjs")]);
run("node", ["--check", path.join(projectRoot, "scripts", "codex_runner.mjs")]);
run("node", ["--check", path.join(projectRoot, "static", "app.js")]);

run(py, ["-m", "unittest", "discover", "-s", path.join(projectRoot, "tests"), "-p", "test_*.py", "-v"]);

run("node", [path.join(projectRoot, "tests", "mcp_smoke.mjs")], {
  env: {
    ...process.env,
    LINKANALYZER_MCP_BEARER_TOKEN: "mcp-smoke-token",
    LINKANALYZER_TEST_DATA_DIR: path.join(projectRoot, "data", "mcp-smoke"),
  },
});

// --- Empaquetado ---
fs.mkdirSync(distDir, { recursive: true });
fs.rmSync(stagingRoot, { recursive: true, force: true });
fs.mkdirSync(stagingRoot, { recursive: true });

const artifacts = [
  newArtifact("linkanalizer-web", [
    "app.py",
    "linkanalizer_core.py",
    "index.html",
    "static",
    "scripts/codex_runner.mjs",
    "scripts/start-web.ps1",
    "package.json",
    "package-lock.json",
    "README.md",
  ]),
  newArtifact("linkanalizer-mcp", [
    "scripts/mcp_server.mjs",
    "scripts/start-mcp.ps1",
    "package.json",
    "package-lock.json",
    ".mcp.json",
    "README.md",
  ]),
  newArtifact("linkanalizer-codex-skill", [".agents/skills/analyze-social-link=>analyze-social-link"]),
  newArtifact("linkanalizer-claude-skill", [".claude/skills/analyze-social-link=>analyze-social-link"]),
  newArtifact("linkanalizer-codex-plugin", [
    "integrations/codex/linkanalizer/.codex-plugin=>.codex-plugin",
    "integrations/codex/linkanalizer/.mcp.json=>.mcp.json",
    "integrations/codex/linkanalizer/scripts/start-mcp.ps1=>scripts/start-mcp.ps1",
    "integrations/codex/linkanalizer/skills=>skills",
    "scripts/mcp_server.mjs=>scripts/mcp_server.mjs",
    "package.json=>package.json",
    "package-lock.json=>package-lock.json",
  ]),
  newArtifact("linkanalizer-claude-plugin", [
    ".claude-plugin/plugin.json",
  ]),
  newArtifact("linkanalizer-chatgpt", [
    "chatgpt/openapi.yaml",
  ]),
];

const manifest = {
  product: "LinkAnalizer",
  generated_at: new Date().toISOString(),
  artifacts: artifacts.map((a) => ({
    name: a.name,
    artifact: a.artifact,
    sha256: a.sha256,
    bytes: a.bytes,
  })),
};

fs.writeFileSync(path.join(distDir, "build-manifest.json"), JSON.stringify(manifest, null, 2));
fs.rmSync(stagingRoot, { recursive: true, force: true });
console.log(JSON.stringify(manifest, null, 2));
