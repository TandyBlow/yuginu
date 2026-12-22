"""Generic card semantics index from cards.cdb, V2 JSON, and raw Lua."""
import json
import re
import sqlite3
from pathlib import Path

from .core import load_cards
from .semantics_effects import effect_fact
from .semantics_lua import extract_functions, parse_procedure

V2_DB = "script_model/_out/v2.sqlite3"


def _self_special(effects, funcs):
    for e in effects:
        if ("EFFECT_SPSUMMON_PROC" in e["codes"] and
                "LOCATION_HAND" in e["ranges"] and
                "EFFECT_TYPE_FIELD" in e["types"]):
            names = e.get("funcs", {}).get("SetValue") or []
            vt = funcs.get(names[0], "") if names else ""
            m = re.search(r"return\s+0\s*,\s*(0x[0-9a-fA-F]+|\d+)", vt)
            mask = int(m.group(1), 0) if m else None
            return {"effect_id": e["id"], "count_limit": e["count_limit"],
                    "zone_mask": mask,
                    "center_only": bool(mask is not None and (mask & 4)),
                    "from": "hand"}
    return None


class SemanticIndex:
    def __init__(self, root=None, corpus=None, cards=None):
        from .core import root_path
        self.root = Path(root or root_path())
        self.owns_corpus = corpus is None
        if corpus is None:
            from ..r6.card_overlay import make_overlay_corpus
            corpus = make_overlay_corpus(root=self.root)
        self.corpus = corpus
        self.cards = cards or load_cards(self.root)
        self.db = sqlite3.connect(
            f"file:{self.root / V2_DB}?mode=ro", uri=True)
        self.facts = {}
        self._raw_cache = {}

    def raw_lua(self, cid):
        if cid not in self._raw_cache:
            path = f"script/c{cid}.lua"
            text = ""
            if self.corpus is not None:
                try:
                    text = self.corpus.load(path, "lua").decode("utf-8", "replace")
                except Exception:
                    text = ""
            self._raw_cache[cid] = text
        return self._raw_cache[cid]

    def card(self, cid):
        cid = int(cid)
        if cid in self.facts:
            return self.facts[cid]
        row = self.db.execute(
            "select json from v2_script where path=?",
            (f"script/c{cid}.lua",)).fetchone()
        if row is None:
            fact = {"id": cid, "db": self.cards.get(cid), "effects": [],
                    "self_special": None, "self_summon": None,
                    "procedure": {"method": None}, "self_locks": [],
                    "raw_has_script": False, "missing_v2": True,
                    "center_required_effects": [], "level_changes": [],
                    "desc_map": {}}
            self.facts[cid] = fact
            return fact
        doc = json.loads(row[0])
        raw = self.raw_lua(cid)
        funcs = extract_functions(raw)
        effects = []
        for e in doc.get("effects", []):
            if "@" in str(e.get("node_id", "")):
                continue
            effects.append(effect_fact(e, funcs, raw))
        proc = parse_procedure(raw, funcs)
        if (proc.get("method") or "").startswith("synchro"):
            proc["method"] = "synchro"
        locks = []
        if "EFFECT_CANNOT_SPECIAL_SUMMON" in raw and "TYPE_SYNCHRO" in raw:
            locks.append({"scope": "extra_non_synchro"})
        self_summon = None
        for e in effects:
            if e["self_summon"] and "LOCATION_HAND" in e["source_locations"]:
                self_summon = e
                break
        center_required = [e["id"] for e in effects
                           if e["condition_requires_center"] and
                           e["kind"] in ("ignition", "quick", "trigger_optional",
                                         "trigger_forced", "activate")]
        level_changes = [{"effect_id": e["id"], **e["level_change"]}
                         for e in effects if e.get("level_change")]
        desc_map = {}
        for e in effects:
            idx = e.get("desc_idx")
            if isinstance(idx, int):
                desc_map[idx] = e
                desc_map[cid * 16 + idx] = e
        self.facts[cid] = {
            "id": cid, "db": self.cards.get(cid), "effects": effects,
            "self_special": _self_special(effects, funcs),
            "self_summon": self_summon, "procedure": proc,
            "self_locks": locks, "raw_has_script": bool(raw),
            "missing_v2": False, "center_required_effects": center_required,
            "level_changes": level_changes, "desc_map": desc_map,
            "trigger_center_required": bool(
                center_required and any(e["kind"].startswith("trigger")
                                        for e in effects
                                        if e["id"] in center_required)),
        }
        return self.facts[cid]

    def load_all(self, codes):
        return {int(c): self.card(c) for c in codes}

    def close(self):
        self.db.close()
        if getattr(self, "owns_corpus", False):
            self.corpus.close()


def card_matches_filter(card_fact, filt, exclude_code=None):
    db = card_fact.get("db") or {}
    typ = int(db.get("type", 0))
    if exclude_code is not None and int(card_fact["id"]) == int(exclude_code):
        if filt.get("not_self"):
            return False
    if filt.get("setcards"):
        sc = int(db.get("setcode", 0))
        if not any((sc & s) == s for s in filt["setcards"]):
            return False
    for tm in filt.get("type_masks") or ():
        mask = int(tm["mask"])
        if tm.get("all"):
            if (typ & mask) != mask:
                return False
        elif (typ & mask) == 0:
            return False
    lv = int(db.get("level", 0))
    if filt.get("level_max") is not None and lv > filt["level_max"]:
        return False
    if filt.get("level_min") is not None and lv < filt["level_min"]:
        return False
    if filt.get("is_tuner") and not (typ & 4096):
        return False
    if filt.get("is_continuous_spell"):
        if not ((typ & 2) and (typ & 131072)):
            return False
    if filt.get("is_continuous_trap"):
        if not ((typ & 4) and (typ & 131072)):
            return False
    return True
