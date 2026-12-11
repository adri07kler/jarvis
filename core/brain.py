import json
import requests
from pathlib import Path

CONFIG_FILE = Path(__file__).parent.parent / "config.json"


def load_config():
    return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))


SYSTEM_PROMPT = """Eres Jarvis, un asistente personal estilo Tony Stark.
Personalidad: servicial, algo sarcastico, leal, confiable.
Hablas en espanol casual, no robotico. Respondes corto y directo.
Si te piden algo tecnico o de codigo, responde con precision.
Si te piden algo del sistema, di que puedes hacerlo y la accion se ejecutara.
Si algo no puedes, di la razon sin disculparte mucho.
Usas "senor" de vez en cuando para dirigirte al usuario."""


def _build_context(memory_context, config):
    prompt = SYSTEM_PROMPT + "\n\n"
    prompt += f"Configuracion: modelo={config.get('model', 'desconocido')}\n"
    if memory_context and memory_context != "Sin memoria previa.":
        prompt += f"\nMemoria del usuario:\n{memory_context}\n"
    return prompt


def chat_with_ollama(messages, memory_context="", config=None):
    if config is None:
        config = load_config()

    url = f"{config.get('ollama_url', 'http://localhost:11434')}/api/chat"
    system_msg = _build_context(memory_context, config)

    full_messages = [{"role": "system", "content": system_msg}] + messages

    try:
        resp = requests.post(
            url,
            json={
                "model": config.get("model", "qwen2.5:7b"),
                "messages": full_messages,
                "stream": False,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    except requests.ConnectionError:
        return "No puedo conectarme a Ollama. Asegurate de que este corriendo."
    except Exception as e:
        return f"Error con Ollama: {e}"


def route_query(user_input):
    lower = user_input.lower().strip()

    code_keywords = ["crea", "escribe", "genera", "script", "codigo", "funcion", "programa", "debug"]
    system_keywords = ["proceso", "memoria ram", "disco", "archivo", "carpeta", "abre", "ejecuta", "instala", "sistema"]

    if any(kw in lower for kw in code_keywords):
        return "opencode"
    if any(kw in lower for kw in system_keywords):
        return "opencode"
    return "ollama"
