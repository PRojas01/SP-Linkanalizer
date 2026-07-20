# Delegado: la lógica real vive en scripts/build.mjs (Node.js, multiplataforma),
# para que el build funcione igual en Windows, Linux y macOS sin duplicar el proceso.
# Se conserva este archivo solo por compatibilidad con quien lo invoque directo en Windows.
$ErrorActionPreference = "Stop"
node (Join-Path $PSScriptRoot "build.mjs")
