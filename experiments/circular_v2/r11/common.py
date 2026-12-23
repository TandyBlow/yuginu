"""Shared R11 paths, decks, and result writers."""
import csv
import hashlib
import json
import time
from pathlib import Path

from ..r8 import core

R11_DIR = Path(__file__).resolve().parent
V2_DIR = R11_DIR.parent
OUT = V2_DIR / "r11_results"
R10_DECKS = V2_DIR / "r10_results" / "reoptimize" / "decks.json"
R10_SEEDS = list(range(900000, 900150))
R11_HOLDOUT_SEEDS = list(range(950000, 950100))

# extra deck sets: original 14 vs candidate 15 (adds 5559570)
def deck_sets():
    d = json.loads(R10_DECKS.read_text(encoding="utf-8"))["candidates"]
    orig = core.load_r6_deck(core.ELF_ORIG)
    cand = core.load_r6_deck(core.ELF_CAND)
    extra14 = [int(x) for x in orig["extra"]]
    extra15 = [int(x) for x in cand["extra"]]
    main = {n: {int(k): int(v) for k, v in d[n]["main_counts"].items()}
            for n in ("original", "program_r9", "expanded_full")}
    return {
        "A": {"main": main["original"], "extra": extra14,
              "label": "human_main+14extra", "main_name": "original",
              "extra_name": "orig14"},
        "B": {"main": main["original"], "extra": extra15,
              "label": "human_main+15extra", "main_name": "original",
              "extra_name": "cand15"},
        "C": {"main": main["expanded_full"], "extra": extra14,
              "label": "r10prog_main+14extra", "main_name": "expanded_full",
              "extra_name": "orig14"},
        "D": {"main": main["expanded_full"], "extra": extra15,
              "label": "r10prog_main+15extra", "main_name": "expanded_full",
              "extra_name": "cand15"},
        "E": {"main": main["program_r9"], "extra": extra15,
              "label": "r9prog_main+15extra", "main_name": "program_r9",
              "extra_name": "cand15"},
        "F": {"main": main["program_r9"], "extra": extra14,
              "label": "r9prog_main+14extra", "main_name": "program_r9",
              "extra_name": "orig14"},
    }


def ensure(sub):
    p = OUT / sub
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                    encoding="utf-8")
    return path


def write_csv(path, rows, fields=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return path
    fields = fields or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return path


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Timer:
    def __init__(self):
        self.t0 = time.perf_counter()
        self.marks = {}

    def mark(self, key):
        self.marks[key] = round(time.perf_counter() - self.t0, 3)
        return self.marks[key]

    def elapsed(self):
        return round(time.perf_counter() - self.t0, 3)
