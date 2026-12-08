import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)

def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()

def load_config(name):
    if name not in {"rules", "intents", "questions", "policy"}:
        raise ValueError("unknown configuration")
    return json.loads((ROOT / "config" / (name + ".json")).read_text())
