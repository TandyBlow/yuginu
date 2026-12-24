"""Paths, deck groups and JSON/CSV helpers for R18."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R18 = ROOT / "experiments/circular_v2/r18"
OUT = ROOT / "experiments/circular_v2/r18_results"
D = "experiments/circular_v2/"
DECK_ZHANJI = D + "r5_decks/原神.ydk"
DECK_YAOSHENG = D + "r5_decks/耀圣.ydk"
DECK_R10 = D + "r10_results/reoptimize/original.ydk"
DECK_R11 = D + "r11_results/decks/yaosheng_r11_candidate.ydk"
GROUPS = {
    "A_zhanji_vs_yaosheng": (DECK_ZHANJI, DECK_YAOSHENG),
    "B_yaosheng_vs_zhanji": (DECK_YAOSHENG, DECK_ZHANJI),
    "C_r10_vs_zhanji": (DECK_R10, DECK_ZHANJI),
    "D_r11_vs_yaosheng": (DECK_R11, DECK_YAOSHENG),
    "E_r10_vs_r11": (DECK_R10, DECK_R11),
}
ZHANJI_MAIN = DECK_ZHANJI
YAOSHENG_MAIN = DECK_YAOSHENG


def ensure(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return p


def write_csv(path, rows, fields=None):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        p.write_text("", encoding="utf-8")
        return p
    fields = fields or list(rows[0].keys())
    with p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return p


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)
