"""Shared paths, card metadata, route spec, and artifact helpers for R7."""
import hashlib
import json
import sqlite3
from pathlib import Path

from ..native_duel import find_root
from ..r5 import specs
from ..r6.core import (ELF_CAND, ELF_ORIG, R6_ACCEPTANCE, load_r6_deck,
                       r6_cfg, sha256_file, write_json, read_json)
from ..r6.inputs import _single as r6_single

HERE = Path(__file__).resolve().parent
V2_DIR = HERE.parent
R7_DIR = V2_DIR / "r7_results"
REPLAY_PATH = R6_ACCEPTANCE / "r7_lucina_replay.json"

ROUTE_CODES = {
    "lucina": 13597785, "chick": 12375297, "rooster": 42302563,
    "blue": 59581480, "crystal": 50954680, "green": 64491754,
    "wind": 56651978, "yellow": 85976588, "red": 24092792,
    "baronne": 84815190,
}

TYPE_MONSTER = 1
TYPE_SPELL = 2
TYPE_TRAP = 4
TYPE_FUSION = 64
TYPE_SYNCHRO = 8192
TYPE_XYZ = 8388608
TYPE_LINK = 67108864
TYPE_TUNER = 4096
TYPE_EFFECT = 32


def root_path():
    return find_root()


def ensure_dir(sub):
    path = R7_DIR / sub
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_replay():
    return read_json(REPLAY_PATH)


def load_cards(root=None):
    root = Path(root or root_path())
    db = sqlite3.connect(f"file:{root / 'cards.cdb'}?mode=ro", uri=True)
    db.text_factory = bytes
    out = {}
    try:
        rows = db.execute(
            "select datas.id,texts.name,datas.type,datas.atk,datas.def,"
            "datas.level,datas.race,datas.attribute,datas.setcode "
            "from datas join texts on datas.id=texts.id")
        for cid, name, typ, atk, df, lv, race, attr, setcode in rows:
            out[int(cid)] = {
                "id": int(cid),
                "name": name.decode("utf-8", "replace") if isinstance(name, bytes) else name,
                "type": int(typ), "atk": int(atk), "def": int(df),
                "level": int(lv), "race": int(race), "attribute": int(attr),
                "setcode": int(setcode),
            }
    finally:
        db.close()
    return out


def card_name(cards, code):
    row = cards.get(int(code))
    return row["name"] if row else str(code)


def lucina_spec(deck_name, root=None, seed=7):
    root = Path(root or root_path())
    deck = load_r6_deck(deck_name, root)
    spec = r6_single(deck, ROUTE_CODES["lucina"], root)
    spec["name"] = f"r7_{Path(deck_name).stem}_{seed}"
    spec["seed"] = int(seed)
    return spec


def route_cfg(**kw):
    base = dict(node_budget=300, time_budget=30.0)
    base.update(kw)
    return r6_cfg(**base)


def write_artifact(sub, name, obj):
    path = ensure_dir(sub) / name
    rec = write_json(path, obj)
    return {"path": str(path), "sha256": rec["sha256"], "bytes": rec["bytes"]}


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def jsonable(obj):
    if isinstance(obj, set):
        return sorted(jsonable(x) for x in obj)
    if isinstance(obj, bytes):
        return obj.hex()
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(x) for x in obj]
    if hasattr(obj, "__dataclass_fields__"):
        return jsonable(obj.__dict__)
    return obj
