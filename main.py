import sys
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core.brain import load_config
from core.memory import load_memory


def check_ollama(config):
    url = config.get("ollama_url", "http://localhost:11434")
    try:
        resp = requests.get(f"{url}/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        model = config.get("model", "qwen2.5:7b")
        found = any(model in m for m in models)
        if not found:
            print(f"[WARN] Modelo '{model}' no encontrado en Ollama.")
            print(f"  Modelos disponibles: {', '.join(models)}")
            print(f"  Ejecuta: ollama pull {model}")
        return True
    except Exception:
        print("[ERROR] Ollama no esta corriendo.")
        print("  Ejecuta: ollama serve")
        return False


def register_auto_start():
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        command = f'"{sys.executable}" "{Path(__file__).resolve()}"'
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE
        ) as key:
            try:
                current, _ = winreg.QueryValueEx(key, "Jarvis")
            except FileNotFoundError:
                current = None
            if current != command:
                winreg.SetValueEx(key, "Jarvis", 0, winreg.REG_SZ, command)
                print("[OK] Auto-start registrado en Windows.")
    except Exception as e:
        print(f"[WARN] No se pudo registrar auto-start: {e}")


def main():
    config = load_config()
    memory = load_memory()

    print("=== JARVIS ===")
    print(f"Modelo: {config.get('model', 'qwen2.5:7b')}")
    print(f"Voz: {config.get('voice', 'es-MX-DaliaNeural')}")

    if not check_ollama(config):
        print("\nContinuando sin Ollama... (algunas funciones no estaran disponibles)")

    opencode_port = config.get("opencode_port", 11435)
    print(f"Opencode listo (modo bajo demanda, puerto {opencode_port}).")

    if config.get("auto_start", True):
        register_auto_start()

    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QFont
    from ui.main_window import JarvisWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Jarvis")
    app.setFont(QFont("Segoe UI", 10))

    window = JarvisWindow()
    window.show()

    exit_code = app.exec()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
