"""R23.1 paths, decks registry and IO helpers."""
import hashlib
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R231 = Path(__file__).resolve().parent
OUT = ROOT / "experiments/circular_v2/r231_results"
CACHE = ROOT / "experiments/circular_v2/r231_cache"
R23_DECKS = ROOT / "experiments/circular_v2/r23/decks"
R231_DECKS = R231 / "decks"
CARD_DB = ROOT / "cards.cdb"
STRINGS = ROOT / "strings.conf"
V2_SCRIPT_DB = ROOT / "script_model/_out/v2.sqlite3"
V2_INDEX_DB = ROOT / "experiments/circular_v2/r12_cache/index_v2.sqlite3"

R23_DECK_FILES = {
    "zhanji": "zhanji.ydk", "yaosheng": "yaosheng.ydk", "hero": "hero.ydk",
    "vs": "vs.ydk", "labrynth": "labrynth.ydk", "speedroid": "speedroid.ydk",
    "dogmatika": "dogmatika.ydk", "fiendsmith": "fiendsmith.ydk",
    "icebarrier_built": "icebarrier_40.ydk",
    "floowandereeze_built": "floowandereeze_40.ydk",
}
R231_DECK_NAMES = (
    "d_plain", "d_shaddoll", "d_sky_striker", "d_eldlich",
    "d_synchro_grave", "d_chaos_dragon", "d_snake_eye", "d_starcup",
    "d_pk", "d_thunder", "d_witchcraft", "d_icebarrier_link",
)
DECK_LABELS = {
    "zhanji": "斩机", "yaosheng": "耀圣", "hero": "英雄",
    "vs": "征服斗魂", "dogmatika": "教导", "labrynth": "白银城",
    "fiendsmith": "刻魔光道珠泪", "speedroid": "疾行机人",
    "icebarrier_built": "冰结界(本地构筑)",
    "floowandereeze_built": "随风旅鸟(本地构筑)",
    "d_plain": "基础环境", "d_shaddoll": "影依烙印环境",
    "d_sky_striker": "闪刀姬环境", "d_eldlich": "黄金国控制环境",
    "d_synchro_grave": "同调墓地环境", "d_chaos_dragon": "混沌龙/暗黑界环境",
    "d_snake_eye": "蛇眼炎族环境", "d_starcup": "星杯通常怪兽环境",
    "d_pk": "幻影骑士团环境", "d_thunder": "雷龙环境",
    "d_witchcraft": "魔女术环境", "d_icebarrier_link": "冰结界含Link-1环境",
}


def deck_path(name):
    if name in R23_DECK_FILES:
        return R23_DECKS / R23_DECK_FILES[name]
    if name in R231_DECK_NAMES:
        return R231_DECKS / (name + ".ydk")
    return R231_DECKS / (name + ".ydk")


def all_deck_names():
    return list(R23_DECK_FILES) + list(R231_DECK_NAMES)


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
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha_obj(obj):
    blob = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)


def timer():
    return time.perf_counter()
