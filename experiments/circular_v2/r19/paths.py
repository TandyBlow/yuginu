"""Paths and IO helpers for R19."""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R19 = ROOT / "experiments/circular_v2/r19"
OUT = ROOT / "experiments/circular_v2/r19_results"
CACHE = ROOT / "experiments/circular_v2/r19_cache"
R18_OUT = ROOT / "experiments/circular_v2/r18_results"
D = "experiments/circular_v2/"

DECKS = {
    "user_zhanji": D + "r5_decks/原神.ydk",
    "user_yaosheng": D + "r5_decks/耀圣.ydk",
    "r10_expanded": D + "r10_results/reoptimize/expanded_full.ydk",
    "r11_candidate": D + "r11_results/decks/yaosheng_r11_candidate.ydk",
    "r11_alt975": D + "r11_results/decks/yaosheng_r11_candidate_alt975.ydk",
    "r10_original": D + "r10_results/reoptimize/original.ydk",
    "r9_program": D + "r10_results/reoptimize/program_r9.ydk",
}
OPP_ZHANJI = D + "r5_decks/原神.ydk"
OPP_YAOSHENG = D + "r5_decks/耀圣.ydk"
R18_GROUPS = {
    "A_zhanji_vs_yaosheng": (DECKS["user_zhanji"], DECKS["user_yaosheng"]),
    "B_yaosheng_vs_zhanji": (DECKS["user_yaosheng"], DECKS["user_zhanji"]),
    "C_r10_vs_zhanji": (DECKS["r10_original"], DECKS["user_zhanji"]),
    "D_r11_vs_yaosheng": (DECKS["r11_candidate"], DECKS["user_yaosheng"]),
    "E_r10_vs_r11": (DECKS["r10_original"], DECKS["r11_candidate"]),
}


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


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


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


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)


def wilson(k, n, z=1.96):
    if n <= 0:
        return [0.0, 0.0]
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(max(0.0, (c - h) / den), 6),
            round(min(1.0, (c + h) / den), 6)]


def paired_diff_ci(a, b, z=1.96):
    """Newcombe paired difference CI for binary outcomes (a - b)."""
    n = min(len(a), len(b))
    x1 = sum(1 for i in range(n) if a[i] and not b[i])
    x2 = sum(1 for i in range(n) if b[i] and not a[i])
    if n <= 0:
        return {"delta": 0.0, "ci": [0.0, 0.0], "n": 0,
                "a_only": 0, "b_only": 0}
    d = (x1 - x2) / n
    p1, p2 = sum(a[:n]) / n, sum(b[:n]) / n
    l1, u1 = wilson(sum(a[:n]), n)
    l2, u2 = wilson(sum(b[:n]), n)
    lo = d - math.sqrt(max(0.0, (p1 - l1) ** 2 + (u2 - p2) ** 2))
    hi = d + math.sqrt(max(0.0, (u1 - p1) ** 2 + (p2 - l2) ** 2))
    return {"delta": round(d, 6), "ci": [round(lo, 6), round(hi, 6)],
            "n": n, "a_only": x1, "b_only": x2}
