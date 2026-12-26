"""Card pool and semantic action lookup for R25.10."""
import json
import sqlite3
import time
from collections import defaultdict
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F

from . import paths as P, semantics as SM

TYPE_TOKEN = 0x4000
SEM_CACHE = P.CACHE / "sem_full.json"


def full_cids():
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        ids = [int(r[0]) for r in con.execute("select id from datas order by id")]
    finally:
        con.close()
    out = []
    for cid in ids:
        try:
            if int(C.meta(cid).get("type") or 0) & TYPE_TOKEN:
                continue
        except Exception:
            pass
        out.append(cid)
    return out


def _load_sem():
    if not SEM_CACHE.exists():
        return None
    try:
        doc = P.read_json(SEM_CACHE)
        return doc.get("cards") or {}
    except Exception:
        return None


class Pool:
    def __init__(self, name, main, extra, actions=None, source=""):
        self.name = name
        self.main = [int(c) for c in main]
        self.extra = [int(c) for c in extra]
        self.cids = self.main + self.extra
        self.main_set = set(self.main)
        self.extra_set = set(self.extra)
        self._actions = actions if actions is not None else _load_sem() or {}
        self.source = source
        self._query_cache = {}
        self._feat_cache = {}
        self._built = False
        self._index = None

    def actions(self, cid):
        cid = int(cid)
        v = self._actions.get(str(cid))
        if v is None:
            v = [dict(a) for a in SM.build_actions(cid)]
            self._actions[str(cid)] = v
        return v

    def matches(self, cid, flt):
        return SM.filter_match(int(cid), flt or {})

    def query(self, flt, zone="DECK", cap=None):
        key = (json.dumps(flt or {}, sort_keys=True, ensure_ascii=False),
               zone, cap)
        if key in self._query_cache:
            return list(self._query_cache[key])
        zone = str(zone or "DECK").upper()
        if zone in ("EXTRA", "EDECK", "EX"):
            base = self.extra
        elif zone in ("MAIN", "DECK"):
            base = self.main
        else:
            base = self.cids
        out = [c for c in base if self.matches(c, flt or {})]
        self._query_cache[key] = out
        return list(out[:cap]) if cap else list(out)

    def feat(self, cid):
        cid = int(cid)
        if cid in self._feat_cache:
            return self._feat_cache[cid]
        m = C.meta(cid)
        typ = int(m.get("type") or 0)
        acts = self.actions(cid)
        extra = bool(C.is_extra(cid))
        lv = C.level(cid)
        desc = m.get("desc") or ""
        f = {
            "cid": cid, "name": m.get("name") or str(cid), "desc": desc,
            "type": typ, "attr": int(m.get("attribute") or 0),
            "race": int(m.get("race") or 0), "level": lv,
            "setcodes": C.setcodes(cid), "extra": extra,
            "is_monster": bool(typ & C.TYPE_MONSTER),
            "is_spell": bool(typ & C.TYPE_SPELL),
            "is_trap": bool(typ & C.TYPE_TRAP),
            "is_tuner": bool(typ & C.TYPE_TUNER),
            "normal_summonable": (not extra) and bool(typ & C.TYPE_MONSTER) and \
                not (typ & 0x4000) and \
                1 <= lv <= 4 and "不能通常召唤" not in desc and "不能召唤" not in desc,
            "actions": acts,
            "hand_self_special": any(
                a.get("tkind") is None and "HAND" in a.get("zones", []) and
                not a.get("external") and
                any(mv["op"] in ("summon_self", "special_summon_other") and
                    (mv["op"] != "summon_self" or mv.get("self"))
                    for mv in a.get("moves") or ())
                for a in acts),
            "gy_actions": [a for a in acts if "GRAVE" in a.get("zones", [])],
            "hand_actions": [a for a in acts if "HAND" in a.get("zones", [])],
            "field_actions": [a for a in acts if "MZONE" in a.get("zones", [])],
            "search_actions": [a for a in acts if any(
                mv["op"] in ("search", "to_hand") and "DECK" in mv["from"]
                for mv in a.get("moves") or ())],
            "dump_actions": [a for a in acts if any(
                mv["op"] == "send_to_grave" and "DECK" in mv["from"]
                for mv in a.get("moves") or ())],
            "self_grave_actions": [a for a in acts if any(
                c.get("kind") in ("send_self_to_grave", "discard") and
                c.get("self") and "HAND" in c.get("zones", [])
                for c in a.get("costs") or ())],
        }
        self._feat_cache[cid] = f
        return f

    def build_index(self):
        if self._index is not None:
            return self._index
        t0 = time.perf_counter()
        idx = {"by_op": defaultdict(list), "by_gy": [], "by_search": [],
               "by_dump": [], "by_hand": [], "by_selfspec": [],
               "by_normal": [], "by_event": defaultdict(list)}
        for cid in self.cids:
            f = self.feat(cid)
            for a in f["actions"]:
                for mv in a.get("moves") or ():
                    idx["by_op"][mv["op"]].append((cid, a.get("eid"), mv))
                if a.get("kind") == "trigger_optional" or a.get("tkind"):
                    for ev in a.get("events") or ():
                        idx["by_event"][str(ev)].append((cid, a.get("eid")))
            if f["gy_actions"]:
                idx["by_gy"].append(cid)
            if f["search_actions"]:
                idx["by_search"].append(cid)
            if f["dump_actions"]:
                idx["by_dump"].append(cid)
            if f["hand_actions"]:
                idx["by_hand"].append(cid)
            if f["hand_self_special"]:
                idx["by_selfspec"].append(cid)
            if f["normal_summonable"]:
                idx["by_normal"].append(cid)
        idx["build_s"] = round(time.perf_counter() - t0, 2)
        self._index = idx
        return idx


def load_pool(spec="all"):
    spec = str(spec or "all")
    if spec in ("all", "full", "cdb"):
        ids = full_cids()
        main = [c for c in ids if not C.is_extra(c)]
        extra = [c for c in ids if C.is_extra(c)]
        return Pool("all", main, extra, source="cards.cdb non-token cards")
    path = P.R259_POOLS / (spec + ".json")
    if not path.exists():
        path = P.POOLS / (spec + ".json")
    if not path.exists():
        raise FileNotFoundError("pool not found: %s" % spec)
    doc = P.read_json(path)
    return Pool(doc.get("name") or spec, doc["main_cids"],
                doc["extra_cids"], source=str(path))


def pool_summary(pool):
    idx = pool.build_index()
    return {"name": pool.name, "main": len(pool.main), "extra": len(pool.extra),
            "total": len(pool.cids), "source": pool.source,
            "sem_cached": len(pool._actions),
            "n_gy_cards": len(idx["by_gy"]),
            "n_search_cards": len(idx["by_search"]),
            "n_dump_cards": len(idx["by_dump"]),
            "n_hand_cards": len(idx["by_hand"]),
            "n_normal": len(idx["by_normal"]),
            "n_self_special": len(idx["by_selfspec"]),
            "index_build_s": idx["build_s"]}

from .pool_fill import (filter_filler, is_main_monster, neutral_filler_pool)
