"""Paths and IO helpers for R25.6."""
import hashlib
import json
from pathlib import Path

from experiments.circular_v2.r255 import paths as P255

R256 = Path(__file__).resolve().parent
V2 = R256.parent
ROOT = R256.parents[2]
OUT = V2 / "r256_results"
POOL_DIR = OUT / "pools"
CARD_DB = P255.CARD_DB
LFLIST = Path("D:/software/MDPro3/Data/lflist.conf")
R23_DECKS = P255.R23_DECKS
R25_DECKS = P255.R25_DECKS
MD_DECK = Path("D:/software/MDPro3/Deck")

read_json = P255.read_json
write_json = P255.write_json
write_text = P255.write_text
read_ydk = P255.read_ydk
write_ydk = P255.write_ydk
name = P255.name
base_cid = P255.base_cid
label = P255.label
canonical_sha = P255.canonical_sha
sha256_file = P255.sha256_file


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_result(name_, obj):
    return write_json(OUT / name_, obj)


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)
