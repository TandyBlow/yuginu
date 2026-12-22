"""JSON checkpoint helpers for resumable R5 experiment runs."""
from pathlib import Path
import hashlib
import json
import os


def to_jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (set, frozenset)):
        return [to_jsonable(x) for x in sorted(obj, key=str)]
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(x) for x in obj]
    if isinstance(obj, (bytes, bytearray)):
        return obj.hex()
    if hasattr(obj, "item"):
        try:
            return obj.item()
        except Exception:
            return str(obj)
    return obj


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(to_jsonable(obj), f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return path


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def item_cache(cache_dir, key, fn):
    safe = hashlib.sha1(str(key).encode()).hexdigest()[:16]
    path = Path(cache_dir) / f"{safe}.json"
    got = load_json(path)
    if got is not None:
        return got
    val = fn()
    save_json(path, val)
    return val
