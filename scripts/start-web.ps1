$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location -LiteralPath $projectRoot

if (Test-Path -LiteralPath (Join-Path $projectRoot "package-lock.json")) {
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot "node_modules"))) {
        npm ci
        if ($LASTEXITCODE -ne 0) {
            throw "No se pudieron instalar las dependencias de Node.js."
        }
    }
}

python app.py
