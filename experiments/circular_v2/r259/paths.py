"""Paths and IO for R25.9 (thin wrapper over R25.8 helpers)."""
from pathlib import Path

from experiments.circular_v2.r258 import paths as P258

R259 = Path(__file__).resolve().parent
OUT = R259.parent / "r259_results"
CACHE = OUT / "cache"
POOLS = OUT / "pools"
TACTICS = OUT / "tactics"
DECKS = OUT / "decks"
ENGINE = OUT / "engine"
REPORTS = OUT / "reports"
ACCEPT = OUT / "acceptance"
ABLATION = OUT / "ablation"
PERF = OUT / "perf"
FREEZE = OUT / "freeze"

read_json = P258.read_json
write_json = P258.write_json
write_text = P258.write_text
read_ydk = P258.read_ydk
write_ydk = P258.write_ydk
card_name = P258.card_name
card_names = P258.card_names
sha_obj = P258.sha_obj
CARD_DB = P258.CARD_DB
V2_DB = P258.V2_DB
R23_DECKS = P258.R23_DECKS
R25_DECKS = P258.R25_DECKS
ENV_DECKS = P258.ENV_DECKS
R256_OUT = P258.R256_OUT
R258_OUT = P258.OUT


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_out(rel, obj):
    return write_json(OUT / rel, obj)


def read_out(rel):
    return read_json(OUT / rel)


def exists(rel):
    return (OUT / rel).exists()


def utf8_stdio():
    import io
    import sys
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    except Exception:
        pass
