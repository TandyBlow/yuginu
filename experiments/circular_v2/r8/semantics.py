"""Semantic source selection: raw_lua_only / v2_only / hybrid with metrics."""
import json
import sqlite3
import time
from pathlib import Path

from ..native_duel import find_root
from ..r6.card_overlay import make_overlay_corpus
from .core import load_cards
from .lua_raw import raw_card_fact
from .lua_v2 import v2_card_fact
from .semantics_merge import merge_facts

MODES = ("raw_lua_only", "v2_only", "hybrid")
V2_DB = "script_model/_out/v2.sqlite3"


def _empty_fact(cid, db, source, reason):
    return {
        "id": int(cid), "db": db, "effects": [], "self_special": None,
        "procedure": {"method": None, "known": False, "unknown": [reason]},
        "locks": {"static": [], "unknown": [], "all": []},
        "raw_has_script": False, "missing_source": True,
        "missing_reason": reason, "source": source,
        "level_changes": [], "center_required_effects": [],
        "unknown": [reason],
    }


class SemanticSource:
    def __init__(self, mode="hybrid", root=None, cards=None, corpus=None):
        if mode not in MODES:
            raise ValueError(f"unknown semantic mode: {mode}")
        self.mode = mode
        self.root = Path(root or find_root())
        self.cards = cards or load_cards(self.root)
        self.owns_corpus = corpus is None
        self.corpus = corpus or make_overlay_corpus(root=self.root)
        self.db = sqlite3.connect(
            f"file:{self.root / V2_DB}?mode=ro", uri=True)
        self.facts = {}
        self._raw_cache = {}
        self.extract_seconds = 0.0
        self.cards_extracted = 0
        self._v2_cache = {}

    def raw_lua(self, cid):
        if cid not in self._raw_cache:
            try:
                data = self.corpus.load(f"script/c{cid}.lua", "lua")
                self._raw_cache[cid] = data.decode("utf-8", "replace")
            except Exception:
                self._raw_cache[cid] = ""
        return self._raw_cache[cid]

    def v2_doc(self, cid):
        if cid not in self._v2_cache:
            row = self.db.execute(
                "select json from v2_script where path=?",
                (f"script/c{cid}.lua",)).fetchone()
            self._v2_cache[cid] = json.loads(row[0]) if row else None
        return self._v2_cache[cid]

    def card(self, cid):
        cid = int(cid)
        if cid in self.facts:
            return self.facts[cid]
        t0 = time.perf_counter()
        db = self.cards.get(cid)
        raw = v2 = None
        if self.mode in ("raw_lua_only", "hybrid"):
            text = self.raw_lua(cid)
            raw = raw_card_fact(cid, db, text) if text else _empty_fact(
                cid, db, "raw_lua_only", "missing_raw_lua")
        if self.mode in ("v2_only", "hybrid"):
            doc = self.v2_doc(cid)
            if doc is None:
                v2 = _empty_fact(cid, db, "v2_only", "missing_v2_record")
            else:
                v2 = v2_card_fact(cid, db, doc)
        if self.mode == "raw_lua_only":
            fact = raw
        elif self.mode == "v2_only":
            fact = v2
        else:
            fact = merge_facts(raw, v2)
        fact["source_mode"] = self.mode
        self.extract_seconds += time.perf_counter() - t0
        self.cards_extracted += 1
        self.facts[cid] = fact
        return fact

    def load_all(self, codes):
        return {int(c): self.card(int(c)) for c in codes}

    def metrics(self):
        out = {
            "mode": self.mode, "cards": len(self.facts),
            "extract_seconds": round(self.extract_seconds, 6),
            "effects": 0, "effects_with_actions": 0,
            "effects_with_condition": 0, "effects_with_cost": 0,
            "effects_with_target_filter": 0,
            "effects_with_count_limit": 0,
            "effects_with_source_locations": 0,
            "unknown_effects": 0, "cards_missing_source": 0,
            "cards_with_procedure": 0, "procedures_known": 0,
            "static_locks": 0, "effect_locks": 0,
        }
        for f in self.facts.values():
            out["cards_missing_source"] += int(bool(f.get("missing_source")))
            if f.get("procedure", {}).get("method"):
                out["cards_with_procedure"] += 1
                out["procedures_known"] += int(
                    bool(f["procedure"].get("known")))
            out["static_locks"] += len(f.get("locks", {}).get("static", ()))
            for e in f.get("effects", ()):
                out["effects"] += 1
                cov = e.get("coverage") or {}
                out["effects_with_actions"] += int(bool(cov.get("actions")))
                out["effects_with_condition"] += int(bool(cov.get("condition")))
                out["effects_with_cost"] += int(bool(cov.get("cost")))
                out["effects_with_target_filter"] += int(
                    bool(cov.get("selection_filter")))
                out["effects_with_count_limit"] += int(
                    bool(cov.get("count_limit")))
                out["effects_with_source_locations"] += int(
                    bool(cov.get("source_locations")))
                out["unknown_effects"] += int(bool(e.get("unknown")))
                out["effect_locks"] += len(e.get("applies_locks", ()))
        return out

    def close(self):
        self.db.close()
        if self.owns_corpus:
            self.corpus.close()
