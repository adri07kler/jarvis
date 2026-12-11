import os
import re
from typing import NamedTuple

from core import browser, desktop, system
from core.permission import classify_action, is_blacklisted


class Action(NamedTuple):
    """Resultado de interpretar una peticion de Jarvis.

    kind: 'free' (responder), 'confirm' (pedir permiso) o 'deny' (bloqueada).
    type: 'text' para respuestas libres, o el comando a ejecutar al confirmar.
    params: argumentos del comando (el primero es el mensaje si type == 'text').
    description: texto legible para el dialogo de confirmacion o para el chat.
    """

    kind: str
    type: str
    params: tuple
    description: str = ""


def _say(text):
    return Action("free", "text", (text,), text)


def _guarded(type_, params, description, raw_input):
    """Accion que modifica el sistema: la blacklist decide entre confirm y deny."""
    kind = classify_action(raw_input)
    if kind == "free":
        kind = "confirm"  # estas acciones siempre modifican el sistema
    return Action(kind, type_, tuple(params), description)


def interpret(user_input):
    """Interpreta una peticion de control.

    Devuelve un Action, o None si no es una peticion de control (hablar normal).
    """
    lower = (user_input or "").lower().strip()

    # ---- Rutas rapidas nativas: "entra a X y haz Y" (sin opencode) ----
    m = re.match(r"entra (a|en|a la|en la)\s+(.+)", lower)
    if m:
        rest = m.group(2)
        # separa "X y haz Y"
        rest2 = re.split(r"\s+y\s+", rest, maxsplit=1)
        destino = rest2[0].strip()
        accion = rest2[1].strip() if len(rest2) > 1 else ""
        go = _entra_a(destino, accion)
        if go:
            return go

    # ---- DEFINICION resumida: "que es X" ----
    m = re.match(r"que es (un |una |el |la )?(.+)", lower)
    if m and lower.startswith("que es "):
        term = m.group(2).strip()
        return _say(browser.web_definition(term))
    if lower.startswith(("definicion de ", "significado de ", "que significa ")):
        term = re.sub(r"^(definicion de |significado de |que significa )\s*", "", lower).strip()
        return _say(browser.web_definition(term))

    # ---- YOUTUBE: reproducir/buscar video ----
    if any(kw in lower for kw in ["video", "youtube"]):
        term = re.sub(r"^(reproduce|reproducir|pon|poner|busca|buscar|abre)\s+el?\s+(video\s+)?(de\s+)?"
                      r"(youtube\s+|en\s+youtube\s+)?", "", lower).strip()
        term = re.sub(r"\s+(en\s+)?(youtube|el\s+video)$", "", term).strip()
        if term:
            url = f"https://www.youtube.com/results?search_query={term.replace(' ', '+')}"
            return _say(system.open_url(url))

    # ---- SPOTIFY: reproducir cancion/artista especifico (UIA, sin opencode) ----
    m = re.match(r"(pon|poner|ponme|reproduce|reproducir)\s+(en\s+spotify\s+|la\s+cancion\s+|una\s+cancion\s+de\s+|cancion\s+de\s+)?(.+)", lower)
    if m:
        term = m.group(3).strip()
        term = re.sub(r"\s+(en|de)\s+spotify$", "", term).strip()
        term = re.sub(r"^(al\s+|a\s+la\s+|a\s+el\s+|a\s+|del\s+|de\s+el\s+|de\s+la\s+|de\s+|el\s+|la\s+|los\s+|las\s+)", "", term).strip()
        if term and term not in ("musica", "la musica", "el", "la"):
            return _say(desktop.spotify_play(term))

    # ---- CONTROL multimedia (Spotify/musica) ----
    if lower.startswith(("pausa", "reproduce", "reproducir", "play", "continua", "pon", "poner",
                         "musica", "siguiente", "adelante", "anterior", "atras", "mute", "volumen")) \
            and "youtube" not in lower:
        if lower.startswith(("siguiente cancion", "siguiente canción")) or lower.strip() in ("siguiente", "adelante"):
            return _say(system.media_next())
        if lower.startswith("anterior") or lower.strip() == "atras":
            return _say(system.media_prev())
        # si hay un termino despues del verbo, reproducirlo en spotify
        if lower.startswith(("reproduce", "reproducir", "pon", "poner")):
            term = re.sub(r"^(reproduce|reproducir|pon|poner)\s+(al\s+|a\s+|el\s+|la\s+|los\s+|las\s+)?", "", lower).strip()
            if term:
                return _say(desktop.spotify_play(term))
        return _say(system.media_toggle())

    # ---- BUSCAR en la web (automatizacion Chromium, visible) ----
    if lower.startswith(("busca ", "buscar ")):
        term = re.sub(r"^(busca|buscar)\s+", "", lower).strip()
        return _say(browser.web_search(term))

    # ---- ABRIR URL / navegar (navegador normal del usuario) ----
    if lower.startswith(("abre ", "navega a ", "ve a ", "abrir ")):
        url = browser.resolve_url(lower)
        if url:
            return _say(system.open_url(url))

    # ---- abrir aplicacion conocida ----
    m = re.match(r"abre\s+(la\s+)?(app\s+)?(.+)", lower)
    if m and lower.startswith("abre"):
        nombre = m.group(3).strip()
        if nombre in system.APP_ALIASES:
            return _say(system.open_application(nombre))
        if "\\" in nombre or "/" in nombre or nombre.rstrip("/\\") in FOLDER_ALIASES:
            return _say(system.open_folder(_folder_path(nombre)))

    # ---- LEER contenido de una ventana/app (UIA) ----
    if lower.startswith(("lee la ventana", "lea la ventana", "lee la app", "lea la app",
                         "lee el contenido de la ventana", "lea el contenido de la ventana")):
        term = re.sub(r"^(lee|lea)( el contenido de)? (la ventana|la app) (de |llamada )?", "", lower).strip()
        return _say(desktop.read_window(term))

    # ---- LEER archivo ----
    if "lee " in lower or "muestra el contenido" in lower or "abre el archivo" in lower:
        path = _extract_path(lower)
        if path:
            return _say(system.read_file(path))

    # ---- listar archivos ----
    if "lista archivos" in lower or "que hay en" in lower:
        parts = lower.split("en")
        dir_path = parts[-1].strip() if len(parts) > 1 else "."
        return _say(system.list_files(_folder_path(dir_path)))

    # ---- crear carpeta (MODIFICA -> confirm) ----
    m = re.match(r"crea (una |la )?carpeta (llamada )?(.+?)( en (.+))?$", lower)
    if m and "carpeta" in lower:
        nombre = m.group(3).strip()
        base = m.group(5).strip() if m.group(5) else "."
        path = str(_folder_path(base)) + "\\" + nombre
        return _guarded("mkdir", (path,), f"Crear carpeta: {path}", lower)

    # ---- ESTADO del sistema ----
    if "procesos" in lower or "que apps estan" in lower:
        return _say(system.execute_read("procesos"))
    if "ram" in lower:
        return _say(system.execute_read("ram"))
    if "disco" in lower:
        return _say(system.execute_read("disco"))
    if "cpu" in lower:
        return _say(system.execute_read("cpu"))
    if "status del sistema" in lower or "como va la compu" in lower:
        return _say(system.get_system_summary())

    # ---- INTERACCION con aplicaciones de escritorio (UIA) ----

    # listar ventanas abiertas
    if "que ventanas" in lower or "ventanas abiertas" in lower or "muestra las ventanas" in lower:
        return _say(desktop.list_windows())

    # activar ventana (traer al frente)
    m = re.match(r"activa( la)? (ventana|x ventana)?\s*de?\s*(.+)", lower)
    if m and lower.startswith("activa"):
        return _say(desktop.activate_window(m.group(3).strip()))

    # cerrar app (MODIFICA -> confirm)
    if lower.startswith(("cierra la app ", "cierra ", "cierra la ventana ")):
        nombre = re.sub(r"^(cierra la app |cierra la ventana |cierra )\s*", "", lower).strip()
        return _guarded("close_app", (nombre,), f"Cerrar la app: {nombre}", lower)

    # escribir en una app (MODIFICA -> confirm): "escribe HOLA en notepad"
    m = re.match(r"escribe\s+(.+?)\s+en\s+(.+)", user_input.strip())
    if m and lower.startswith("escribe"):
        texto, destino = m.group(1).strip(), m.group(2).strip()
        return _guarded(
            "type_text",
            (destino, texto),
            f"Escribir '{texto}' en {destino}",
            lower,
        )

    # ---- abrir documento/libro/presentacion en blanco de Office ----
    for app in ("powerpoint", "word", "excel", "ppt"):
        if app in lower and ("en blanco" in lower or "nuevo documento" in lower
                             or "nueva presentacion" in lower or "presentacion nueva" in lower
                             or "libro nuevo" in lower or "crea una presentacion" in lower):
            return _guarded("blank_doc", (app,), f"Abrir documento en blanco en {app}", lower)

    return None


FOLDER_ALIASES = {"descargas", "documentos", "escritorio"}


def _folder_path(name):
    base = {
        "descargas": os.path.join(os.path.expanduser("~"), "Downloads"),
        "documentos": os.path.join(os.path.expanduser("~"), "Documents"),
        "escritorio": os.path.join(os.path.expanduser("~"), "Desktop"),
    }
    name = name.rstrip("/\\").lower()
    return base.get(name) or os.path.abspath(os.path.expanduser(name))


def _extract_path(lower):
    for kw in ["lee ", "muestra el contenido de ", "abre el archivo "]:
        if kw in lower:
            return lower.split(kw)[-1].strip()
    return None


def execute_confirmed(action):
    """Ejecuta una accion aprobada por el usuario."""
    if not isinstance(action, Action):
        return f"Accion invalida: {action}"

    if is_blacklisted(" ".join(str(p) for p in action.params)):
        return "Accion bloqueada por seguridad."

    if action.type == "mkdir":
        return system.create_dir(action.params[0])
    if action.type == "close_app":
        return desktop.close_app(action.params[0])
    if action.type == "type_text":
        destino, texto = action.params
        return desktop.type_text(destino, texto)
    if action.type == "blank_doc":
        return desktop.open_blank_document(action.params[0])
    return f"Accion no implementada: {action.type}"


# ---- Handlers compartidos por interpret() y _entra_a() ----

def _spotify_action(accion=""):
    opened = system.open_application("spotify")
    if accion:
        if any(kw in accion for kw in ["play", "reproduce", "dale", "da", "continua"]):
            return _say(opened + "\n" + system.media_toggle())
        if any(kw in accion for kw in ["pausa", "para", "pause", "stop"]):
            return _say(opened + "\n" + system.media_toggle())
        if any(kw in accion for kw in ["siguiente", "next"]):
            return _say(opened + "\n" + system.media_next())
        if any(kw in accion for kw in ["anterior", "prev"]):
            return _say(opened + "\n" + system.media_prev())
    return _say(opened)


def _youtube_action(accion=""):
    if accion:
        term = re.sub(r"^(busca|buscar|reproduce|reproducir|pon|poner)\s+(el\s+)?(video\s+)?", "", accion).strip()
        if term:
            url = f"https://www.youtube.com/results?search_query={term.replace(' ', '+')}"
            return _say(system.open_url(url))
    return _say(system.open_url("https://www.youtube.com"))


def _office_action(app, accion=""):
    if accion and any(kw in accion for kw in ["en blanco", "nuevo", "crea", "haz"]):
        return _guarded("blank_doc", (app,), f"Abrir documento en blanco en {app}", accion)
    return _say(system.open_application(app))


def _entra_a(destino, accion):
    """Interpreta 'entra a [destino] y [accion]' y devuelve un Action o None."""
    d = destino.lower()

    if "spotify" in d:
        return _spotify_action(accion)

    if "youtube" in d or "tu tobe" in d or "yutu" in d:
        return _youtube_action(accion)

    for app in ("powerpoint", "word", "excel", "ppt"):
        if app in d:
            return _office_action(app, accion)

    # --- app generica: solo abre la app ---
    for app_name in system.APP_ALIASES:
        if app_name in d:
            return _say(system.open_application(app_name))

    return None
