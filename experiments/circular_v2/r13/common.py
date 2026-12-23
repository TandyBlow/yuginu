"""Shared paths, index context and JSON helpers for R13."""
import json
import sqlite3
import time
from pathlib import Path

from ..r12 import common as r12common

R13_DIR = Path(__file__).resolve().parent
OUT = R13_DIR.parent / "r13_results"
CACHE = R13_DIR.parent / "r13_cache"
DEFAULT_INDEX = R13_DIR.parent / "r12_cache" / "index_v2.sqlite3"


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return p


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def card_meta(cid):
    return r12common.card_meta(cid)


def card_name(cid):
    return r12common.card_meta(cid).get("name")


def rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 1048576.0, 1)
    except Exception:
        return None


class Ctx:
    """Read-only view over the R12 V2 relation index."""

    def __init__(self, index_path=None):
        self.index_path = str(index_path or DEFAULT_INDEX)
        self.conn = sqlite3.connect(self.index_path)
        self._meta = {}
        self._prov = {}
        self._card = {}
        self._effect = {}
        self.queries = 0

    def close(self):
        self.conn.close()

    def meta(self, cid):
        cid = int(cid)
        if cid not in self._meta:
            self._meta[cid] = card_meta(cid)
        return self._meta[cid]

    def card(self, cid):
        cid = int(cid)
        if cid not in self._card:
            self.queries += 1
            row = self.conn.execute(
                "select json from card where card_id=?", (cid,)).fetchone()
            self._card[cid] = json.loads(row[0]) if row else None
        return self._card[cid]

    def effect(self, cid, eid):
        key = (int(cid), eid)
        if key not in self._effect:
            card = self.card(cid) or {}
            found = None
            for e in card.get("effects") or ():
                if e.get("effect_id") == eid:
                    found = e
                    break
            self._effect[key] = found
        return self._effect[key]

    def provs(self, kind, name):
        key = (kind, name)
        if key not in self._prov:
            self.queries += 1
            rows = self.conn.execute(
                "select card_id,effect_id,json from provision "
                "where kind=? and name=?", key).fetchall()
            out = []
            for cid, eid, blob in rows:
                try:
                    out.append({"card_id": int(cid), "effect_id": eid,
                                "atom": json.loads(blob)})
                except Exception:
                    continue
            out.sort(key=lambda r: (r["card_id"], r["effect_id"] or ""))
            self._prov[key] = out
        return self._prov[key]

    def reqs(self, kind, name):
        self.queries += 1
        rows = self.conn.execute(
            "select card_id,effect_id,json from requirement "
            "where kind=? and name=?", (kind, name)).fetchall()
        out = []
        for cid, eid, blob in rows:
            try:
                out.append({"card_id": int(cid), "effect_id": eid,
                            "atom": json.loads(blob)})
            except Exception:
                continue
        return out

    def all_card_ids(self):
        self.queries += 1
        return [r[0] for r in self.conn.execute(
            "select card_id from card order by card_id")]


class Budget:
    """Shared search budget + counters."""

    def __init__(self, max_nodes=20000, time_limit=30.0, max_solutions=8):
        self.max_nodes = int(max_nodes)
        self.time_limit = float(time_limit)
        self.max_solutions = int(max_solutions)
        self.nodes = 0
        self.candidates = 0
        self.pruned = 0
        self.propagations = 0
        self.cache_hits = 0
        self.unsat_hits = 0
        self.solutions = 0
        self.duplicates = 0
        self.first_solution_sec = None
        self.exhausted = False
        self.t0 = time.perf_counter()

    def ok(self):
        if self.exhausted:
            return False
        if self.nodes >= self.max_nodes:
            self.exhausted = True
            return False
        if time.perf_counter() - self.t0 > self.time_limit:
            self.exhausted = True
            return False
        return True

    def elapsed(self):
        return round(time.perf_counter() - self.t0, 3)

    def stats(self):
        return {"nodes": self.nodes, "candidates": self.candidates,
                "pruned": self.pruned, "propagations": self.propagations,
                "cache_hits": self.cache_hits, "unsat_hits": self.unsat_hits,
                "solutions": self.solutions, "duplicates": self.duplicates,
                "first_solution_sec": self.first_solution_sec,
                "exhausted": self.exhausted,
                "elapsed_sec": self.elapsed()}
