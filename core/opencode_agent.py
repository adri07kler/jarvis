import subprocess
import shutil
import json
from pathlib import Path

OPENCODE_PATH = None


def _find_opencode():
    global OPENCODE_PATH
    if OPENCODE_PATH:
        return OPENCODE_PATH
    path = shutil.which("opencode")
    if path:
        OPENCODE_PATH = path
        return path
    candidates = [
        Path.home() / "AppData" / "Roaming" / "npm" / "node_modules" / "opencode-ai" / "bin" / "opencode.exe",
        Path.home() / "AppData" / "Local" / "Programs" / "opencode" / "opencode.exe",
    ]
    for c in candidates:
        if c.exists():
            OPENCODE_PATH = str(c)
            return str(c)
    npm_path = Path.home() / "AppData" / "Roaming" / "npm" / "opencode.cmd"
    if npm_path.exists():
        OPENCODE_PATH = str(npm_path)
        return str(npm_path)
    return None


def send_task(task, timeout=120):
    # ponytail: standalone `opencode run --format json`. Sin servidor propio,
    # sin PIDs, sin puertos, sin riesgo de matar la sesion del usuario.
    exe = _find_opencode()
    if not exe:
        return "[Opencode no disponible - no se encontro el ejecutable]"

    cmd = [exe, "run", "--format", "json", "--auto", task]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return _parse_output((result.stdout or "") + (result.stderr or ""))
    except subprocess.TimeoutExpired:
        return "[Opencode: la tarea tardo demasiado y se cancelo]"
    except Exception as e:
        return f"[Opencode error: {e}]"


def _parse_output(raw):
    if not raw or not raw.strip():
        return "Silencio de Opencode. No produjo salida."

    text_parts = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            frame = json.loads(line)
        except Exception:
            continue
        ftype = frame.get("type", "")
        part = frame.get("part", {}) or {}
        if ftype == "text" or (part.get("type") == "text" and ftype in ("text", "message.part", "message.updated")):
            t = part.get("text") or frame.get("content") or ""
            if isinstance(t, str) and t.strip():
                text_parts.append(t.strip())

    if text_parts:
        return "\n".join(text_parts).strip()[:3000]
    return "Opencode completo la tarea"
