# SP-Linkanalizer - Extension VS Code

Extension de VS Code (compatible con Cursor y Windsurf) que añade un panel lateral para interactuar con el servidor MCP de SP-Linkanalizer.

## Características

- **Panel lateral** en la Activity Bar con dashboard de análisis
- **Crear análisis sociales** directamente desde el editor
- **Listar y consultar** análisis existentes
- **Iniciar/detener** el servidor MCP del proyecto
- Compatible con VS Code, Cursor y Windsurf (todos comparten la base de VS Code)

## Requisitos

- [Node.js](https://nodejs.org/) ≥ 18
- Python 3.10+
- El proyecto SP-Linkanalizer clonado localmente
- `npm install` ejecutado en la raíz del proyecto

## Instalación local (desarrollo)

```bash
cd linkAnalizer/extension
npm install
```

### Desde VSIX (paquete pre-compilado)

```bash
# Compilar el .vsix
npm install -g @vscode/vsce
cd linkAnalizer/extension
vsce package

# Instalar
code --install-extension sp-linkanalizer-0.3.0.vsix
```

### Cursor / Windsurf

```bash
# Cursor
cursor --install-extension sp-linkanalizer-0.3.0.vsix

# Windsurf
windsurf --install-extension sp-linkanalizer-0.3.0.vsix
```

## Uso

1. Abrir la carpeta del proyecto en VS Code/Cursor/Windsurf
2. Hacer clic en el ícono de gráfico (🔗) en la Activity Bar
3. Configurar el token de autenticación (se muestra en la consola al iniciar el servidor web)
4. Usar las acciones del panel: crear análisis, listar trabajos, iniciar/detener MCP

## Configuración

En Settings (Ctrl+,):

- `linkanalizer.projectRoot`: Ruta al directorio raíz del proyecto
- `linkanalizer.serverPort`: Puerto del servidor web (default: 8000)
- `linkanalizer.autoStart`: Iniciar MCP automáticamente al abrir el panel

## Compilar para distribución

```bash
cd linkAnalizer/extension
npm install -g @vscode/vsce
vsce package
```

Esto genera `sp-linkanalizer-0.3.0.vsix` listo para instalar.

## Seguridad

- Solo se conecta a `127.0.0.1` (localhost)
- Requiere token de autenticación Bearer
- No almacena credenciales en disco
- No evita firewalls ni controles de acceso
