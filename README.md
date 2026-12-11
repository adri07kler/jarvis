# Jarvis

Asistente de escritorio para Windows con cara animada, voz (TTS/STT) y control
de la maquina. Usa Ollama para conversar, OpenCode para tareas de codigo y
UI Automation para manejar aplicaciones.

## Requisitos

- Windows 10/11
- Python 3.10+
- [Ollama](https://ollama.com) corriendo en `http://localhost:11434`
- (Opcional) [OpenCode](https://opencode.ai) en el `PATH` para delegar tareas
- (Opcional) Navegador Chromium de Playwright para busquedas web

```powershell
pip install -r requirements.txt
playwright install chromium
ollama pull qwen2.5:7b
```

## Uso

```powershell
python main.py
```

- **Ctrl+Shift+J**: mostrar/ocultar a Jarvis.
- La ventana se oculta a la bandeja al cerrarla; sigue corriendo en segundo plano.
- El micrófono se activa con el botón **Mic**.
- Las acciones que modifican el sistema (crear carpetas, cerrar apps, escribir
  texto) piden confirmación antes de ejecutarse.

## Configuración

Todo se ajusta en `config.json`:

| Clave | Descripción |
|---|---|
| `model` | Modelo de Ollama (por defecto `qwen2.5:7b`) |
| `voice` | Voz de edge-tts (por defecto `es-MX-DaliaNeural`) |
| `hotkey` | Atajo global (informativo; el registro usa Ctrl+Shift+J) |
| `opencode_port` | Puerto reservado (OpenCode corre bajo demanda) |
| `auto_start` | Registrar el arranque automático con Windows |
| `memory_max_*` | Límites de la memoria persistente |

La memoria del usuario se guarda en `memory.json` (con respaldo en
`memory.bak.json`).

## Estructura

```
main.py            # Arranque y auto-start
core/
  actions.py       # Intérprete de comandos -> Action
  brain.py         # Ollama + ruteo a OpenCode
  browser.py       # URLs, búsquedas y definiciones (Playwright)
  desktop.py       # UI Automation: ventanas, Spotify, Office
  memory.py        # Memoria persistente
  opencode_agent.py# Delegación a OpenCode
  permission.py    # Lista negra y clasificación de acciones
  system.py        # Apps, archivos, estado del sistema, teclas multimedia
  voice.py         # TTS y STT
ui/
  face.py          # Cara animada
  main_window.py   # Ventana principal, bandeja y hotkey
```
