"""Paths and JSON helpers for R25.2."""
from pathlib import Path

from experiments.circular_v2.r251 import paths as P251

R252 = Path(__file__).resolve().parent
V2 = R252.parent
R251 = P251.R251
OUT = V2 / "r252_results"
R25_OUT = P251.R25_OUT
R12_INDEX = P251.R12_INDEX


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(path, obj):
    return P251.write_json(path, obj)


def read_json(path):
    return P251.read_json(path)


def sha256_file(path):
    return P251.sha256_file(path)


def read_ydk(path):
    return P251.read_ydk(path)


def rel(path):
    return P251.rel(path)
