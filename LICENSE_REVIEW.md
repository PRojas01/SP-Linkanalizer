# Revision de licencias de SP-Linkanalizer

Fecha: 2026-07-19

Marco usado: `../DevControl-v2/docs/12-licensing.md`.

Politica aplicada:

- OK: MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC.
- Revisar: GPL, LGPL, SSPL, Unlicense u otras licencias restringidas.
- Prohibida: AGPL, dependencias sin licencia o licencias no revisadas con restricciones de uso comercial.

## Alcance

- Node raiz: `package.json` y `package-lock.json`.
- Extension VS Code: `extension/package.json` no declara `dependencies` ni `devDependencies`; solo metadatos propios MIT.
- Python: `app.py` y `linkanalizer_core.py` importan solo libreria estandar y el modulo local `linkanalizer_core`; no hay dependencias Python de terceros que auditar.

## Herramientas y fuente

- `npx license-checker --summary`: intentado, pero fallo por red restringida al resolver `license-checker` desde npm (`EAI_AGAIN registry.npmjs.org`).
- Fuente efectiva: campos `license` de `package-lock.json` y paquetes instalados en `node_modules`.

## Resumen Node

| Licencia | Conteo |
|---|---:|
| MIT | 83 |
| Apache-2.0 | 8 |
| ISC | 7 |
| BSD-3-Clause | 2 |
| BSD-2-Clause | 1 |

No aparecen licencias GPL, AGPL, LGPL, SSPL, copyleft fuerte ni dependencias sin campo de licencia en el lockfile auditado.

## Dependencias directas confirmadas

| Dependencia | Version | Licencia | Veredicto | Nota |
|---|---:|---|---|---|
| `@modelcontextprotocol/sdk` | 1.29.0 | MIT | OK | Directa; licencia permisiva permitida. |
| `@openai/codex-sdk` | 0.144.5 | Apache-2.0 | OK | Directa; licencia permisiva permitida. |
| `zod` | 4.4.3 | MIT | OK | Directa; licencia permisiva permitida. |

## Tabla completa de dependencias Node

| Dependencia | Version | Licencia | Veredicto |
|---|---:|---|---|
| `@hono/node-server` | 1.19.14 | MIT | OK |
| `@modelcontextprotocol/sdk` | 1.29.0 | MIT | OK |
| `@openai/codex` | 0.144.5 | Apache-2.0 | OK |
| `@openai/codex` | 0.144.5-darwin-arm64 | Apache-2.0 | OK |
| `@openai/codex` | 0.144.5-darwin-x64 | Apache-2.0 | OK |
| `@openai/codex` | 0.144.5-linux-arm64 | Apache-2.0 | OK |
| `@openai/codex` | 0.144.5-linux-x64 | Apache-2.0 | OK |
| `@openai/codex` | 0.144.5-win32-arm64 | Apache-2.0 | OK |
| `@openai/codex` | 0.144.5-win32-x64 | Apache-2.0 | OK |
| `@openai/codex-sdk` | 0.144.5 | Apache-2.0 | OK |
| `accepts` | 2.0.0 | MIT | OK |
| `ajv` | 8.20.0 | MIT | OK |
| `ajv-formats` | 3.0.1 | MIT | OK |
| `body-parser` | 2.3.0 | MIT | OK |
| `body-parser/node_modules/content-type` | 2.0.0 | MIT | OK |
| `bytes` | 3.1.2 | MIT | OK |
| `call-bind-apply-helpers` | 1.0.2 | MIT | OK |
| `call-bound` | 1.0.4 | MIT | OK |
| `content-disposition` | 1.1.0 | MIT | OK |
| `content-type` | 1.0.5 | MIT | OK |
| `cookie` | 0.7.2 | MIT | OK |
| `cookie-signature` | 1.2.2 | MIT | OK |
| `cors` | 2.8.6 | MIT | OK |
| `cross-spawn` | 7.0.6 | MIT | OK |
| `debug` | 4.4.3 | MIT | OK |
| `depd` | 2.0.0 | MIT | OK |
| `dunder-proto` | 1.0.1 | MIT | OK |
| `ee-first` | 1.1.1 | MIT | OK |
| `encodeurl` | 2.0.0 | MIT | OK |
| `es-define-property` | 1.0.1 | MIT | OK |
| `es-errors` | 1.3.0 | MIT | OK |
| `es-object-atoms` | 1.1.2 | MIT | OK |
| `escape-html` | 1.0.3 | MIT | OK |
| `etag` | 1.8.1 | MIT | OK |
| `eventsource` | 3.0.7 | MIT | OK |
| `eventsource-parser` | 3.1.0 | MIT | OK |
| `express` | 5.2.1 | MIT | OK |
| `express-rate-limit` | 8.6.0 | MIT | OK |
| `fast-deep-equal` | 3.1.3 | MIT | OK |
| `fast-uri` | 3.1.3 | BSD-3-Clause | OK |
| `finalhandler` | 2.1.1 | MIT | OK |
| `forwarded` | 0.2.0 | MIT | OK |
| `fresh` | 2.0.0 | MIT | OK |
| `function-bind` | 1.1.2 | MIT | OK |
| `get-intrinsic` | 1.3.0 | MIT | OK |
| `get-proto` | 1.0.1 | MIT | OK |
| `gopd` | 1.2.0 | MIT | OK |
| `has-symbols` | 1.1.0 | MIT | OK |
| `hasown` | 2.0.4 | MIT | OK |
| `hono` | 4.12.30 | MIT | OK |
| `http-errors` | 2.0.1 | MIT | OK |
| `iconv-lite` | 0.7.3 | MIT | OK |
| `inherits` | 2.0.4 | ISC | OK |
| `ip-address` | 10.2.0 | MIT | OK |
| `ipaddr.js` | 1.9.1 | MIT | OK |
| `is-promise` | 4.0.0 | MIT | OK |
| `isexe` | 2.0.0 | ISC | OK |
| `jose` | 6.2.3 | MIT | OK |
| `json-schema-traverse` | 1.0.0 | MIT | OK |
| `json-schema-typed` | 8.0.2 | BSD-2-Clause | OK |
| `math-intrinsics` | 1.1.0 | MIT | OK |
| `media-typer` | 1.1.0 | MIT | OK |
| `merge-descriptors` | 2.0.0 | MIT | OK |
| `mime-db` | 1.54.0 | MIT | OK |
| `mime-types` | 3.0.2 | MIT | OK |
| `ms` | 2.1.3 | MIT | OK |
| `negotiator` | 1.0.0 | MIT | OK |
| `object-assign` | 4.1.1 | MIT | OK |
| `object-inspect` | 1.13.4 | MIT | OK |
| `on-finished` | 2.4.1 | MIT | OK |
| `once` | 1.4.0 | ISC | OK |
| `parseurl` | 1.3.3 | MIT | OK |
| `path-key` | 3.1.1 | MIT | OK |
| `path-to-regexp` | 8.4.2 | MIT | OK |
| `pkce-challenge` | 5.0.1 | MIT | OK |
| `proxy-addr` | 2.0.7 | MIT | OK |
| `qs` | 6.15.3 | BSD-3-Clause | OK |
| `range-parser` | 1.3.0 | MIT | OK |
| `raw-body` | 3.0.2 | MIT | OK |
| `require-from-string` | 2.0.2 | MIT | OK |
| `router` | 2.2.0 | MIT | OK |
| `safer-buffer` | 2.1.2 | MIT | OK |
| `send` | 1.2.1 | MIT | OK |
| `serve-static` | 2.2.1 | MIT | OK |
| `setprototypeof` | 1.2.0 | ISC | OK |
| `shebang-command` | 2.0.0 | MIT | OK |
| `shebang-regex` | 3.0.0 | MIT | OK |
| `side-channel` | 1.1.1 | MIT | OK |
| `side-channel-list` | 1.0.1 | MIT | OK |
| `side-channel-map` | 1.0.1 | MIT | OK |
| `side-channel-weakmap` | 1.0.2 | MIT | OK |
| `statuses` | 2.0.2 | MIT | OK |
| `toidentifier` | 1.0.1 | MIT | OK |
| `type-is` | 2.1.0 | MIT | OK |
| `type-is/node_modules/content-type` | 2.0.0 | MIT | OK |
| `unpipe` | 1.0.0 | MIT | OK |
| `vary` | 1.1.2 | MIT | OK |
| `which` | 2.0.2 | ISC | OK |
| `wrappy` | 1.0.2 | ISC | OK |
| `zod` | 4.4.3 | MIT | OK |
| `zod-to-json-schema` | 3.25.2 | ISC | OK |

## Veredicto

Con las dependencias actuales, es seguro publicar SP-Linkanalizer bajo MIT: todas las dependencias Node auditadas son permisivas y compatibles con MIT, y no hay dependencias Python de terceros. No se detecto GPL, AGPL, SSPL ni otra licencia copyleft que bloquee la distribucion como producto.

No hace falta proponer reemplazos en este estado. Si en el futuro aparece AGPL/SSPL o una dependencia sin licencia, debe bloquearse la publicacion hasta reemplazarla o recibir aprobacion legal explicita.
