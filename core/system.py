import subprocess
import shutil
import psutil
import os
from pathlib import Path

SAFE_READ_CMDS = {
    "procesos": "Get-Process | Select-Object -First 20 Name, Id, CPU, WorkingSet64 | Format-Table -AutoSize",
    "servicios": "Get-Service | Where-Object {$_.Status -eq 'Running'} | Select-Object -First 20 Name, DisplayName | Format-Table -AutoSize",
    "disco": "Get-PSDrive -PSProvider FileSystem | Select-Object Name, @{N='Libre(GB)';E={[math]::Round($_.Free/1GB,1)}}, @{N='Usado(GB)';E={[math]::Round($_.Used/1GB,1)}} | Format-Table -AutoSize",
    "ram": "$os = Get-CimInstance Win32_OperatingSystem; $total = [math]::Round($os.TotalVisibleMemorySize/1MB,1); $free = [math]::Round($os.FreePhysicalMemory/1MB,1); Write-Output \"RAM: ${free}GB libre de ${total}GB\"",
    "cpu": "Get-CimInstance Win32_Processor | Select-Object Name, LoadPercentage | Format-Table -AutoSize",
    "ip": "Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -ne '127.0.0.1'} | Select-Object IPAddress, InterfaceAlias | Format-Table -AutoSize",
    "sistema": "systeminfo | Select-String -Pattern 'OS Name|OS Version|Total Physical Memory|System Type|Processor'",
}

# Nombres que el usuario da -> comando o ruta para abrir
APP_ALIASES = {
    "chrome": "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "edge": "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "explorador": "explorer",
    "notepad": "notepad",
    "bloc de notas": "notepad",
    "calculadora": "calc",
    "cmd": "cmd",
    "terminal": "wt",
    "paint": "mspaint",
    "netflix": "shell:AppsFolder\\Netflix",
    "excel": "C:\\Program Files\\Microsoft Office\\root\\Office16\\EXCEL.EXE",
    "word": "C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE",
    "powerpoint": "C:\\Program Files\\Microsoft Office\\root\\Office16\\POWERPNT.EXE",
    "ppt": "C:\\Program Files\\Microsoft Office\\root\\Office16\\POWERPNT.EXE",
    "spotify": "start spotify://",
}

# Apps que se abren por ejecutable conocido o por inicio de carpeta
FIND_EXE = {
    "spotify": "spotify",
    "steam": "steam",
    "discord": "discord",
}

# Teclas de medios de Windows (funcionan globalmente, sin admin)
VK_MEDIA_PLAY_PAUSE = 0xB3
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1


def media_key(vk, label):
    """Envia una tecla de medios (play/pause/next/prev) via keybd_event."""
    import ctypes
    KEYEVENTF_KEYUP = 0x0002
    user32 = ctypes.windll.user32
    # keybd_event es mas simple y robusto que SendInput (sin structs fragiles)
    ok = user32.keybd_event(vk, 0, 0, 0)
    ok2 = user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    return f"Tecla de medios ({label}) enviada."


def media_toggle():
    return media_key(VK_MEDIA_PLAY_PAUSE, "play/pausa")


def media_next():
    return media_key(VK_MEDIA_NEXT_TRACK, "siguiente")


def media_prev():
    return media_key(VK_MEDIA_PREV_TRACK, "anterior")


def execute_read(command_key):
    cmd = SAFE_READ_CMDS.get(command_key)
    if not cmd:
        return f"Comando no reconocido: {command_key}. Disponibles: {', '.join(SAFE_READ_CMDS.keys())}"
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=15, encoding="utf-8"
        )
        output = result.stdout.strip()
        if result.stderr.strip():
            output += f"\n[stderr: {result.stderr.strip()[:200]}]"
        return output[:2000] if output else "Sin salida."
    except subprocess.TimeoutExpired:
        return "Timeout ejecutando comando."
    except Exception as e:
        return f"Error: {e}"


def get_system_summary():
    cpu = psutil.cpu_percent(interval=None)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(os.path.abspath(os.sep))
    return (
        f"CPU: {cpu}% | "
        f"RAM: {mem.percent}% ({mem.available // (1024**3)}GB libre) | "
        f"Disco: {disk.percent}% ({disk.free // (1024**3)}GB libre)"
    )


def open_url(url):
    try:
        os.startfile(url)
        return f"Abriendo: {url}"
    except Exception as e:
        return f"Error al abrir URL: {e}"


def open_application(name):
    name = name.lower().strip()
    if name in APP_ALIASES:
        target = APP_ALIASES[name]
        if target.startswith("shell:") or target.startswith("start "):
            os.startfile(target[len("start "):] if target.startswith("start ") else target)
            return f"Abriendo {name}"
        subprocess.Popen([target])
        return f"Abriendo {name}"
    if name in FIND_EXE:
        exe = shutil.which(FIND_EXE[name]) or FIND_EXE[name]
        try:
            subprocess.Popen([exe])
            return f"Abriendo {name}"
        except Exception as e:
            return f"Error abriendo {name}: {e}"
    return f"No conozco la app '{name}'. Conocidas: {', '.join(sorted(APP_ALIASES))}"


def open_folder(path):
    try:
        p = os.path.abspath(os.path.expanduser(path))
        os.startfile(p)
        return f"Abriendo carpeta: {p}"
    except Exception as e:
        return f"Error al abrir carpeta: {e}"


def list_files(directory="."):
    try:
        p = Path(directory).resolve()
        items = []
        for item in sorted(p.iterdir()):
            kind = "DIR" if item.is_dir() else "FILE"
            size = item.stat().st_size if item.is_file() else 0
            items.append(f"[{kind}] {item.name} ({size // 1024}KB)")
        return "\n".join(items[:50]) if items else "Directorio vacio."
    except Exception as e:
        return f"Error: {e}"


def read_file(path):
    try:
        p = Path(path).resolve()
        return p.read_text(encoding="utf-8", errors="replace")[:3000]
    except Exception as e:
        return f"Error leyendo archivo: {e}"


# Acciones que MODIFICAN (requieren confirmacion en la UI)

def create_dir(path):
    try:
        p = Path(path)
        p.mkdir(parents=True, exist_ok=True)
        return f"Creada carpeta: {p}"
    except Exception as e:
        return f"Error creando carpeta: {e}"
