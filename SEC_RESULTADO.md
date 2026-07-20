# Resultado de Remediación de Seguridad — linkAnalizer

**Fecha:** 2026-07-19
**Ejecutado por:** opencode (big-pickle)
**Estado:** COMPLETADO — Sin commit (según instrucciones)

---

## Hallazgo 1: Servidor local sin autenticación (MEDIA)

**Archivos modificados:**
- `app.py` (líneas 1-15, 27, 132-165, 180-215, 253-258)
- `linkanalizer_core.py` (líneas 131-142)

### Cambios implementados:

1. **Token de autenticación aleatorio** (`app.py:27`):
   - Se genera `LOCAL_AUTH_TOKEN = secrets.token_urlsafe(32)` al importar el módulo.
   - Se imprime en consola al arrancar el servidor con instrucciones de uso.

2. **Exigir token en todos los endpoints `/api/*`** (`app.py:135-147, 192-198`):
   - Método `_check_auth()` que valida header `Authorization: Bearer <token>`.
   - Usa `secrets.compare_digest()` para comparación resistente a timing attacks.
   - GET y POST verifican autenticación antes de procesar.
   - Responde `401 Unauthorized` con mensaje claro si falta o es inválido.

3. **Permisos 0600 en archivos de evidencia** (`linkanalizer_core.py:139`):
   - `save_job()` ahora ejecuta `temporary.chmod(0o600)` antes de renombrar.
   - Solo el propietario del proceso puede leer/escribir los archivos JSON de jobs.

---

## Hallazgo 2: SSRF / URLs privadas (MEDIA)

**Archivos modificados:**
- `linkanalizer_core.py` (líneas 92-152)
- `scripts/codex_runner.mjs` (líneas 10-62)

### Cambios implementados:

1. **Validación SSRF en core** (`linkanalizer_core.py:99-152`):
   - Nueva función `is_private_ip(hostname)` que detecta:
     - `localhost`, `127.0.0.1`, `::1`, `0.0.0.0`
     - Rangos RFC 1918: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`
     - Otras redes reservadas: `0.0.0.0/8`, `100.64.0.0/10`, `169.254.0.0/16`
   - Nueva función `is_url_safe(url, source)` que retorna resultado estructurado.
   - `validate_source_url()` ahora llama a `is_url_safe()` y lanza `ValidationError` si es privada.

2. **Validación SSRF en codex_runner.mjs** (`scripts/codex_runner.mjs:10-62`):
   - Función `isPrivateIP()` replicada en JavaScript con la misma lógica.
   - Función `validateURL()` que parsea la URL y verifica el hostname.
   - Validación ejecutada **antes** de construir el prompt para Codex.
   - Si la URL es rechazada, retorna `{ok: false, error: "...", blocked: true}` y `exit(1)`.
   - **Host final se muestra en stderr** antes de ejecutar: `[SECURITY] Host destino: ...`

3. **Allowlist por fuente** (`linkanalizer_core.py:145-152`):
   - `is_url_safe()` acepta parámetro `source` opcional.
   - Si se especifica, verifica que el host coincida con `SOURCE_HOSTS[source]`.

---

## Verificación

### Tests ejecutados: 29/29 PASADOS

```
tests/test_app.py  — 16 tests (incluye 3 auth + 2 SSRF nuevos)
tests/test_core.py — 13 tests (incluye 9 SSRF nuevos)
```

### Tests de seguridad nuevos:

| Test | Archivo | Descripción |
|------|---------|-------------|
| `test_auth_required_for_api_endpoints` | test_app.py | Sin token → 401 |
| `test_auth_with_valid_token` | test_app.py | Token válido → 200 |
| `test_auth_with_invalid_token` | test_app.py | Token inválido → 401 |
| `test_ssrf_rejects_localhost_via_api` | test_app.py | `http://localhost` → 400 |
| `test_ssrf_rejects_private_ip_via_api` | test_app.py | `http://192.168.1.1` → 400 |
| `test_ssrf_rejects_localhost` | test_core.py | `http://localhost` → ValidationError |
| `test_ssrf_rejects_loopback_ip` | test_core.py | `http://127.0.0.1` → ValidationError |
| `test_ssrf_rejects_private_ip_10` | test_core.py | `http://10.0.0.1` → ValidationError |
| `test_ssrf_rejects_private_ip_192_168` | test_core.py | `http://192.168.1.1` → ValidationError |
| `test_ssrf_rejects_private_ip_172_16` | test_core.py | `http://172.16.0.1` → ValidationError |
| `test_ssrf_allows_public_url` | test_core.py | `https://example.com` → válido |
| `test_is_url_safe_blocks_private` | test_core.py | `is_url_safe()` → blocked=true |
| `test_is_url_safe_allows_public` | test_core.py | `is_url_safe()` → blocked=false |

---

## Archivos modificados (resumen)

| Archivo | Cambios |
|---------|---------|
| `app.py` | Token auth, header auth en GET/POST, mensaje en consola |
| `linkanalizer_core.py` | `is_private_ip()`, `is_url_safe()`, SSRF en `validate_source_url()`, permisos 0600 |
| `scripts/codex_runner.mjs` | `isPrivateIP()`, `validateURL()`, rechazo antes del prompt, log de host |
| `tests/test_core.py` | 9 tests SSRF nuevos |
| `tests/test_app.py` | 5 tests auth/SSRF nuevos, helper `request()` con token automático |

---

## Riesgos pendientes

1. **DNS rebinding**: La validación actual verifica el hostname antes de la resolución DNS. Un ataque DNS rebinding podría resolver el hostname a una IP privada después de la validación. Se recomienda resolver DNS y verificar la IP resultante en el momento de la conexión (requiere cambios en `codex_runner.mjs` con `dns.lookup` antes de `thread.run`).

2. **IPv6**: Se verifica `::1` explícitamente pero no se cubren todos los rangos IPv6 privados (`fc00::/7`, `fe80::/10`). Se puede extender `is_private_ip` con `ipaddress.ip_address(hostname).is_private` que ya cubre IPv6.

3. **Token en entorno**: El token se genera por proceso. Si se ejecutan múltiples instancias, cada una tendrá un token distinto. Se podría persistir en archivo con permisos 0600.
