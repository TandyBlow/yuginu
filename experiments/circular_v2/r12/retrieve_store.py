"""Retriever storage, metadata and candidate-record state."""
import json
import sqlite3
import time
from collections import Counter

from . import common
from . import retrieve_base as B
from . import retrieve_match as M

class Store:

    def __init__(self, index_path=None, cards_root=None, max_options=8,
                 max_providers=120, max_cards=40, max_expansions=4000,
                 time_limit=30.0, max_combo=4, keep_child_options=3,
                 max_transform=40):
        path = index_path or common.CACHE / "index_v2.sqlite3"
        self.index_path = str(path)
        self.conn = sqlite3.connect(self.index_path)
        self.cards = {}
        self.max_options = max_options
        self.max_providers = max_providers
        self.max_cards = max_cards
        self.max_expansions = max_expansions
        self.time_limit = time_limit
        self.max_combo = max_combo
        self.keep_child_options = keep_child_options
        self.max_transform = max_transform
        self._prov_cache = {}
        self._card_cache = {}
        self._filter_cache = {}
        self._memo = {}
        self.expansions = 0
        self.t0 = time.perf_counter()
        self.budget_exhausted = False
        self.truncated = Counter()
        self.incomplete = Counter()
        self.candidates = {}
        self.queries = 0
        self.pruned_cycles = 0

    def close(self):
        self.conn.close()

    def meta(self, cid):
        cid = int(cid)
        if cid not in self.cards:
            self.cards[cid] = common.card_meta(cid)
        return self.cards[cid]

    def card_json(self, cid):
        cid = int(cid)
        if cid in self._card_cache:
            return self._card_cache[cid]
        row = self.conn.execute(
            "select json from card where card_id=?", (cid,)).fetchone()
        card = json.loads(row[0]) if row else None
        self._card_cache[cid] = card
        return card

    def effect(self, cid, eid):
        card = self.card_json(cid)
        if not card:
            return None
        for e in card.get("effects") or ():
            if e.get("effect_id") == eid:
                return e
        return None

    def provs(self, kind, name):
        key = (kind, name)
        if key in self._prov_cache:
            return self._prov_cache[key]
        rows = self.conn.execute(
            "select card_id,effect_id,kind,name,json from provision "
            "where kind=? and name=?", key).fetchall()
        out = []
        for cid, eid, k, nm, blob in rows:
            try:
                out.append({"card_id": cid, "effect_id": eid, "kind": k,
                            "name": nm, "atom": json.loads(blob)})
            except Exception:
                continue
        out.sort(key=lambda r: (r["card_id"], r["effect_id"] or ""))
        self._prov_cache[key] = out
        return out

    def matching_cards(self, filt):
        key = json.dumps(filt or {}, sort_keys=True, default=str)
        if key in self._filter_cache:
            return self._filter_cache[key]
        from .v2_filters import filter_is_empty
        if filter_is_empty(filt or {}):
            out = []
        else:
            ids = [r[0] for r in self.conn.execute(
                "select card_id from card order by card_id")]
            out = [cid for cid in ids
                   if M.card_matches_filter(self.meta(cid), filt)]
            self._filter_cache[key] = out
            return out
        self._filter_cache[key] = out
        return out

    def budget_ok(self):
        if self.budget_exhausted:
            return False
        if self.expansions >= self.max_expansions:
            self.budget_exhausted = True
            return False
        if time.perf_counter() - self.t0 > self.time_limit:
            self.budget_exhausted = True
            return False
        return True

    def record_candidate(self, kind, card_id, effect_id, goal, side,
                         depth, satisfied, extra=None):
        if card_id is None:
            return
        extra = extra or {}
        tr = extra.get("transform") if isinstance(
            extra.get("transform"), dict) else {}
        tr_key = (tr.get("card_id"), tr.get("effect_id"),
                  tr.get("moves_card"), tr.get("moves_effect"))
        prov = extra.get("provider") if isinstance(
            extra.get("provider"), dict) else {}
        key = (kind, int(card_id), effect_id, B.goal_key(goal), side,
               depth, prov.get("card_id"), prov.get("effect_id"), tr_key,
               bool(satisfied))
        if key in self.candidates:
            return
        meta = self.meta(card_id)
        rec = {"kind": kind, "card_id": int(card_id),
               "card_name": meta.get("name"), "effect_id": effect_id,
               "goal": B.goal_brief(goal), "goal_key": B.goal_key(goal),
               "provider_side": side, "depth": depth,
               "satisfied": bool(satisfied)}
        if extra:
            rec.update(extra)
        self.candidates[key] = rec

