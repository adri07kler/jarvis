import re

# Acciones que NUNCA se ejecutan aunque el usuario lo pida
BLACKLIST = [
    r"format\s+[a-z]:",
    r"del\s+.*\\windows",
    r"rm\s+-rf\s+/",
    r"remove-item\s+.*\\windows",
    r"diskpart",
    r"reg\s+delete",
    r"net\s+user",
    r"shutdown\s*/s",
    r"cipher\s+/w",
]


def is_blacklisted(action):
    low = (action or "").lower()
    for pat in BLACKLIST:
        if re.search(pat, low):
            return True
    return False


# verbos/acciones que modifican el sistema -> requieren confirmacion
MODIFY_MARKERS = [
    "crea", "cree", "crear", "borra", "borrar", "elimina", "eliminar",
    "mueve", "mover", "muevan", "renombra", "renombrar", "copia", "copiar",
    "descarga", "descargar", "sobreescribe", "escribe en", "modifica",
    "edita", "guardar", "guarda archivo", "instala", "ejecuta script",
    "cierra", "mata proceso", "termina proceso", "formatea",
    "cierra la pc", "apaga", "reinicia la pc",
    "escribe", "escribir", "teclea",
]


def classify_action(user_input):
    """Devuelve 'free', 'confirm' o 'deny'."""
    low = (user_input or "").lower()

    # 1) lista negra -> deny
    if is_blacklisted(low):
        return "deny"

    # 2) acciones que modifican -> confirm
    if any(mark in low for mark in MODIFY_MARKERS):
        return "confirm"

    # 3) todo lo demas (ver, abrir, navegar, stats) -> free
    return "free"
