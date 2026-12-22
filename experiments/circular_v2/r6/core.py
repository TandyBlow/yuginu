"""Shared R6 helpers: paths, decks, configs, artifact hashing."""
import hashlib
import json
from pathlib import Path

from ..native_duel import find_root
from ..r4.ydk import load_ydk
from ..r5.defaults import make_cfg

HERE = Path(__file__).resolve().parent
V2_DIR = HERE.parent
R6_DATA = V2_DIR / "r6_data"
R6_ACCEPTANCE = V2_DIR / "r6_acceptance"
R6_RESULTS = V2_DIR / "r6_results"

NEW_CARD_IDS = (13203964, 64865, 5559570)
MATH_ORIG = "原神.ydk"
MATH_CAND = "原神_candidate.ydk"
ELF_ORIG = "耀圣.ydk"
ELF_CAND = "耀圣_candidate.ydk"


def root_path():
    return find_root()


def ensure_results():
    R6_RESULTS.mkdir(parents=True, exist_ok=True)
    return R6_RESULTS


def load_r6_deck(name, root=None):
    root = Path(root or root_path())
    if name in (MATH_ORIG, ELF_ORIG):
        return load_ydk(V2_DIR / "r5_decks" / name)
    if name in (MATH_CAND, ELF_CAND):
        return load_ydk(R6_ACCEPTANCE / name)
    raise ValueError(f"unknown R6 deck: {name}")


def r6_cfg(node_budget=300, time_budget=60.0, **kw):
    cfg = make_cfg(node_budget=node_budget, time_budget=time_budget, **kw)
    return cfg


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dumps_stable(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, default=str)


def sha256_obj(obj):
    return sha256_bytes(dumps_stable(obj).encode())


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=1, default=str)
    path.write_text(text, encoding="utf-8")
    return {"path": str(path), "sha256": sha256_file(path),
            "bytes": path.stat().st_size}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def artifact_record(rel_path, root=None):
    root = Path(root or root_path())
    path = root / rel_path if not Path(rel_path).is_absolute() else Path(rel_path)
    return {"path": str(rel_path), "sha256": sha256_file(path),
            "bytes": path.stat().st_size}


def card_names(root=None, extra_cdb=None):
    """Read id->name map from base cards.cdb (+ optional overlay cdb)."""
    import sqlite3
    root = Path(root or root_path())
    out = {}
    paths = [root / "cards.cdb"]
    if extra_cdb:
        paths.append(Path(extra_cdb))
    for p in paths:
        db = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            out.update({int(i): n for i, n in db.execute("select id,name from texts")})
        finally:
            db.close()
    return out


def key_codes_present(features):
    """All card codes referenced by a terminal feature dict."""
    f = features or {}
    keys = ("field_codes", "szone_codes", "grave_codes", "hand_codes",
            "removed_codes", "overlay_codes", "extra_codes")
    out = set()
    for k in keys:
        out.update(f.get(k) or ())
    return out
