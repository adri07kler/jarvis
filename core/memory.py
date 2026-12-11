import json
import shutil
from copy import deepcopy
from datetime import datetime
from pathlib import Path

MEMORY_FILE = Path(__file__).parent.parent / "memory.json"
BACKUP_FILE = Path(__file__).parent.parent / "memory.bak.json"

DEFAULT_MEMORY = {
    "user_name": "",
    "facts": [],
    "preferences": {"language": "es", "voice": "es-MX-DaliaNeural"},
    "conversation_summaries": [],
}


def _load():
    if MEMORY_FILE.exists():
        try:
            return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            if BACKUP_FILE.exists():
                try:
                    return json.loads(BACKUP_FILE.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    pass
    return deepcopy(DEFAULT_MEMORY)


def _save(data):
    if MEMORY_FILE.exists():
        shutil.copy2(MEMORY_FILE, BACKUP_FILE)
    MEMORY_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _check_limits(data, config):
    data.setdefault("facts", [])
    data.setdefault("conversation_summaries", [])

    max_facts = config.get("memory_max_facts", 50)
    max_summaries = config.get("memory_max_summaries", 10)

    if len(data["facts"]) > max_facts:
        overflow = data["facts"][: len(data["facts"]) - max_facts]
        combined = " | ".join(f"{f['key']}: {f['value']}" for f in overflow)
        data["conversation_summaries"].append(
            {"date": datetime.now().strftime("%Y-%m-%d"), "summary": f"Recuerdos antiguos: {combined}"}
        )
        data["facts"] = data["facts"][max_facts:]

    if len(data["conversation_summaries"]) > max_summaries:
        data["conversation_summaries"] = data["conversation_summaries"][-max_summaries:]

    size_kb = len(json.dumps(data, ensure_ascii=False).encode("utf-8")) / 1024
    if size_kb > config.get("memory_max_size_kb", 16):
        data["conversation_summaries"] = data["conversation_summaries"][-5:]

    return data


def load_memory():
    return _load()


def save_memory(data, config=None):
    if config:
        data = _check_limits(data, config)
    _save(data)


def add_fact(key, value, config=None):
    data = _load()
    data["facts"] = [f for f in data["facts"] if f["key"] != key]
    data["facts"].append({"key": key, "value": value, "added": datetime.now().strftime("%Y-%m-%d")})
    save_memory(data, config)
    return data


def get_memory_context():
    data = _load()
    parts = []
    if data.get("user_name"):
        parts.append(f"Usuario: {data['user_name']}")
    if data.get("facts"):
        facts_str = ", ".join(f"{f['key']}={f['value']}" for f in data["facts"][-20:])
        parts.append(f"Recuerdos: {facts_str}")
    if data.get("conversation_summaries"):
        recent = data["conversation_summaries"][-3:]
        summaries_str = "; ".join(s["summary"] for s in recent)
        parts.append(f"Conversaciones recientes: {summaries_str}")
    return "\n".join(parts) if parts else "Sin memoria previa."
