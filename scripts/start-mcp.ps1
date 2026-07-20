$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location -LiteralPath $projectRoot

if (-not (Test-Path -LiteralPath (Join-Path $projectRoot "node_modules"))) {
    npm ci
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudieron instalar las dependencias del MCP."
    }
}

$env:LINKANALYZER_PROJECT_ROOT = [string]$projectRoot
& node (Join-Path $projectRoot "scripts\mcp_server.mjs")
