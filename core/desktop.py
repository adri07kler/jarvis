import time

import psutil

from core import system


def _uia():
    import uiautomation as auto
    return auto


def list_windows(limit=20):
    auto = _uia()
    try:
        root = auto.GetRootControl()
        rows = []
        for c in root.GetChildren()[:limit]:
            name = (c.Name or "").strip()
            if not name:
                continue
            rows.append(f"[{c.ClassName}] {name} (pid {c.ProcessId})")
        return "\n".join(rows) if rows else "No hay ventanas visibles."
    except Exception as e:
        return f"Error listando ventanas: {e}"


def _find_window(term):
    auto = _uia()
    term = term.lower()
    root = auto.GetRootControl()
    for c in root.GetChildren():
        name = (c.Name or "").strip().lower()
        cls = (c.ClassName or "").lower()
        if term in name or term in cls:
            return c
    return None


def activate_window(term):
    w = _find_window(term)
    if not w:
        return f"No encontre una ventana que coincida con '{term}'."
    try:
        w.SetActive()
        w.SetFocus()
        return f"Ventana activada: {w.Name}"
    except Exception as e:
        return f"Error activando ventana: {e}"


def close_app(name):
    w = _find_window(name)
    if not w:
        return f"No encontre la app '{name}'."
    try:
        w.GetWindowPattern().Close()
        return f"App cerrada: {name}"
    except Exception as e:
        return f"Error cerrando app: {e}"


def read_window(term, max_chars=2000):
    w = _find_window(term)
    if not w:
        return f"No encontre una ventana que coincida con '{term}'."
    try:
        return _collect_text(w, max_chars)
    except Exception as e:
        return f"Error leyendo ventana: {e}"


def _collect_text(control, max_chars):
    parts = []
    try:
        if getattr(control, "Name", None):
            parts.append(control.Name)
        try:
            val = control.GetValuePattern().Value
            if val:
                parts.append(val)
        except Exception:
            pass
        for child in control.GetChildren()[:30]:
            parts.append(_collect_text(child, max_chars))
    except Exception:
        pass
    text = "\n".join(p for p in parts if p)[:max_chars]
    return text


def type_text(term, text):
    w = _find_window(term)
    if not w:
        return f"No encontre una ventana que coincida con '{term}'."
    try:
        w.SetActive()
        w.SendKeys(text)
        return f"Texto enviado a: {w.Name}"
    except Exception as e:
        return f"Error escribiendo: {e}"


def spotify_play(term):
    """Abre/foco Spotify y busca + reproduce el primer resultado via UIA (Ctrl+K)."""

    # abrir el URI Spotify si aun no esta corriendo
    if not any(p.name().lower() == "spotify.exe" for p in psutil.process_iter(["name"])):
        system.open_application("spotify")

    # esperar a que la ventana de Spotify exista (puede tardar al arrancar)
    w = None
    deadline = time.time() + 20
    while time.time() < deadline:
        w = _find_window("spotify")
        if w:
            break
        time.sleep(0.5)
    if not w:
        return f"No encontre la ventana de Spotify para buscar '{term}'."
    try:
        w.SetActive()
        w.SetFocus()
        time.sleep(0.7)
        w.SendKeys("^k")  # atajo de busqueda de Spotify
        time.sleep(0.7)
        w.SendKeys(term)
        time.sleep(0.3)
        w.SendKeys("{ENTER}")
        return f"Buscando y reproduciendo '{term}' en Spotify."
    except Exception as e:
        return f"Error reproduciendo en Spotify: {e}"


# botones de "en blanco" por app en la pantalla de inicio de Office
BLANK_BUTTONS = {
    "word": "Documento en blanco",
    "excel": "Libro en blanco",
    "powerpoint": "Presentación en blanco",
    "ppt": "Presentación en blanco",
}


def open_blank_document(app):
    """Abre una app de Office y hace clic en su documento/libro/presentacion en blanco."""

    alias = app.lower().strip()
    if alias not in system.APP_ALIASES or alias not in BLANK_BUTTONS:
        return f"No se como abrir un documento en blanco para '{app}'."

    # abrir la app
    system.open_application(alias)
    # esperar a que aparezca la ventana de la app
    button_name = BLANK_BUTTONS[alias]
    process_key = {"word": "winword", "excel": "excel", "powerpoint": "powerpnt"}.get(alias)
    try:
        auto = _uia()
        root = auto.GetRootControl()
        deadline = time.time() + 25
        while time.time() < deadline:
            root = auto.GetRootControl()
            for wnd in root.GetChildren():
                name = (wnd.Name or "").lower()
                if process_key and process_key in (wnd.Name or "").lower():
                    # buscar el boton "en blanco" en esta ventana
                    btn = wnd.ButtonControl(Name=button_name)
                    if btn.Exists(1):
                        wnd.SetActive()
                        btn.Click()
                        return f"Abierta {button_name} en {app}."
            time.sleep(0.5)
        # fallback: si no aparece el boton, maximizamos y damos Ctrl+N
        wnd = _find_window(app)
        if wnd:
            wnd.SetActive()
            wnd.SendKeys("^n")
            return f"Intentando nuevo documento en {app} (atajo)."
        return f"Abri {app} pero no encontre el boton en blanco."
    except Exception as e:
        return f"Error creando documento en blanco: {e}"
