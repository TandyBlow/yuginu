"""R23 paths, IO helpers and deck registry (no historical-answer reads)."""
import hashlib
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R23 = Path(__file__).resolve().parent
OUT = ROOT / "experiments/circular_v2/r23_results"
CACHE = ROOT / "experiments/circular_v2/r23_cache"
CARD_DB = ROOT / "cards.cdb"
STRINGS = ROOT / "strings.conf"
V2_SCRIPT_DB = ROOT / "script_model/_out/v2.sqlite3"
V2_INDEX_DB = ROOT / "experiments/circular_v2/r12_cache/index_v2.sqlite3"
R5 = ROOT / "experiments/circular_v2/r5_decks"

DECK_PATHS = {
    "zhanji": R23 / "decks/zhanji.ydk",
    "yaosheng": R23 / "decks/yaosheng.ydk",
    "hero": R23 / "decks/hero.ydk",
    "vs": R23 / "decks/vs.ydk",
    "labrynth": R23 / "decks/labrynth.ydk",
    "speedroid": R23 / "decks/speedroid.ydk",
    "dogmatika": R23 / "decks/dogmatika.ydk",
    "fiendsmith": R23 / "decks/fiendsmith.ydk",
    "icebarrier_built": R23 / "decks/icebarrier_40.ydk",
    "floowandereeze_built": R23 / "decks/floowandereeze_40.ydk",
}

DECK_LABELS = {
    "zhanji": "斩机", "yaosheng": "耀圣", "hero": "英雄",
    "vs": "征服斗魂", "dogmatika": "教导", "labrynth": "白银城",
    "fiendsmith": "刻魔光道珠泪", "speedroid": "疾行机人",
    "icebarrier_built": "冰结界(本地构筑)", "floowandereeze_built": "随风旅鸟(本地构筑)",
}


def ensure(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return p


def write_text(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def sha_file(path):
    h = hashlib.sha256()
    h.update(Path(path).read_bytes())
    return h.hexdigest()


def sha_obj(obj):
    blob = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def parse_seeds(spec):
    out = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def timer():
    return time.perf_counter()


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)
