"""Semantic index over a card pool: supplies, demands, events, identity, extras."""
import json
from collections import defaultdict

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR
from experiments.circular_v2.r252 import schema as S

from . import semcache as SC

EVENT_OF_OP = {
    "send_to_grave": ["TO_GRAVE"], "discard": ["TO_GRAVE"],
    "discard_effect": ["TO_GRAVE"], "release": ["RELEASED", "TO_GRAVE"],
    "destroy": ["DESTROYED"], "destroy_effect": ["DESTROYED"],
    "banish": ["REMOVED"], "summon_deck": ["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"],
    "revive": ["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"],
    "summon_from_hand": ["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"],
    "summon_self": ["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"],
    "special_summon_other": ["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"],
    "search": ["SEARCHED", "TO_HAND"], "to_hand": ["TO_HAND"],
    "to_deck": ["TO_DECK"], "set_szone": ["SSET"], "draw": ["DRAW"],
}
PROC_ALIAS = {"xyz": "xyz_summon", "link": "link_summon",
              "synchro": "synchro_summon", "fusion": "fusion_summon",
              "contact_fusion": "fusion_summon"}


def normal_summonable(cid):
    if not C.is_monster(cid) or C.is_extra(cid):
        return False
    t = C.type_bits(cid)
    if t & 0x80:
        return False
    lv = C.level(cid)
    if lv < 1 or lv > 4:
        return False
    desc = C.meta(cid).get("desc") or ""
    return "不能通常召唤" not in desc and "不能召唤" not in desc


def card_features(cid, actions):
    cid = int(cid)
    m = C.meta(cid)
    t = int(m.get("type") or 0)
    proc = PR.procedure(cid) if C.is_extra(cid) else {}
    moves, costs, events, supplies = [], [], set(), []
    for a in actions:
        for mv in a.get("moves") or ():
            op = str(mv.get("op"))
            item = {"op": op, "from": list(mv.get("from") or ()),
                    "to": list(mv.get("to") or ()), "filter": mv.get("filter") or {},
                    "count": int(mv.get("count") or 1), "eid": a.get("eid"),
                    "deterministic": op != "draw"}
            moves.append(item)
            supplies.append(item)
            events.update(EVENT_OF_OP.get(op, ()))
            if mv.get("self") and op == "special_summon":
                events.update(["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"])
        for c in a.get("costs") or ():
            costs.append({"kind": c.get("kind"), "zones": list(c.get("zones") or ()),
                          "self": bool(c.get("self")),
                          "filter": c.get("filter") or {},
                          "count": int(c.get("count") or 1)})
        events.update(str(e) for e in a.get("events") or ())
    return {
        "cid": cid, "name": m.get("name") or str(cid), "type": t,
        "attr": int(m.get("attribute") or 0), "race": int(m.get("race") or 0),
        "level": C.level(cid), "setcodes": C.setcodes(cid),
        "is_extra": C.is_extra(cid), "is_monster": C.is_monster(cid),
        "is_spell": C.is_spell(cid), "is_trap": C.is_trap(cid),
        "is_tuner": C.is_tuner(cid), "atk": m.get("atk"), "def": m.get("def"),
        "normal_summonable": normal_summonable(cid),
        "hand_self_special": any(
            (a.get("tkind") is None) and
            "HAND" in [str(z).upper() for z in (a.get("zones") or ())] and
            any(mv.get("op") == "summon_self" and mv.get("self")
                for mv in a.get("moves") or ())
            for a in actions),
        "proc": proc.get("kind"), "proc_spec": proc,
        "actions": actions, "supplies": supplies, "costs": costs,
        "moves": moves, "events": sorted(events),
        "search_actions": [a for a in actions
                           if any(mv["op"] in ("search", "to_hand")
                                  and "DECK" in [str(z).upper() for z in mv["from"]]
                                  for mv in a.get("moves") or ())],
        "gy_triggers": [a for a in actions if a.get("tkind") == "grave"],
        "self_summon_hand": [a for a in actions
                             if a.get("tkind") is None and
                             any(mv["op"] == "summon_self" and
                                 "HAND" in [str(z).upper() for z in mv["from"]]
                                 for mv in a.get("moves") or ())],
        "immediate": [a for a in actions
                      if a.get("tkind") is None and not a.get("external")],
    }


class PoolIndex:
    def __init__(self, pool_name, main_cids, extra_cids):
        self.name = pool_name
        self.main = [int(c) for c in main_cids]
        self.extra = [int(c) for c in extra_cids]
        self.cids = self.main + self.extra
        self._mainset = set(self.main)
        self._extraset = set(self.extra)
        doc = SC.ensure(pool_name, self.cids)
        actions = doc.get("cards") or {}
        self.feat = {}
        for cid in self.cids:
            acts = actions.get(str(cid))
            if acts is None:
                acts = SC.actions_of(pool_name, cid)
            self.feat[cid] = card_features(cid, acts)
        self._build()

    def _build(self):
        self.by_op = defaultdict(list)
        self.by_event = defaultdict(list)
        self.by_cost = defaultdict(list)
        self.by_attr = defaultdict(list)
        self.by_race = defaultdict(list)
        self.by_level = defaultdict(list)
        self.by_setcode = defaultdict(list)
        self.by_proc = defaultdict(list)
        self.by_producer_event = defaultdict(list)
        for cid, f in self.feat.items():
            for mv in f["supplies"]:
                self.by_op[mv["op"]].append((cid, mv))
                for ev in EVENT_OF_OP.get(mv["op"], ()):
                    self.by_producer_event[ev].append((cid, mv))
            for a in f["actions"]:
                for ev in a.get("events") or ():
                    self.by_event[str(ev)].append((cid, a.get("eid")))
                for c in a.get("costs") or ():
                    self.by_cost[str(c.get("kind"))].append((cid, a.get("eid"), c))
            self.by_attr[f["attr"]].append(cid)
            self.by_race[f["race"]].append(cid)
            self.by_level[f["level"]].append(cid)
            for sc in f["setcodes"]:
                self.by_setcode[sc].append(cid)
            if f["is_extra"]:
                self.by_proc[f["proc"]].append(cid)
        self._filter_cache = {}

    def matches(self, cid, flt):
        try:
            return S.matches_filter(int(cid), flt or {})
        except Exception:
            return False

    def query(self, flt, extra=False, main=True, cap=None):
        """All pool cards matching filter; deterministic order; no hidden cap."""
        key = (json.dumps(flt or {}, sort_keys=True, ensure_ascii=False), extra, main)
        if key in self._filter_cache:
            base = self._filter_cache[key]
        else:
            base = []
            if main:
                base += [c for c in self.main if self.matches(c, flt)]
            if extra:
                base += [c for c in self.extra if self.matches(c, flt)]
            self._filter_cache[key] = base
        return list(base[:cap]) if cap else list(base)

    def cards_with_event(self, ev, main_only=True):
        out = []
        for cid, eid in self.by_event.get(str(ev), ()):
            if main_only and cid not in self._mainset:
                continue
            out.append(cid)
        return sorted(set(out))

    def cards_emitting(self, ev, main_only=True):
        out = [cid for cid, _ in self.by_producer_event.get(str(ev), ())]
        if main_only:
            out = [c for c in out if c in self._mainset]
        return sorted(set(out))

    def extra_cards(self, kind=None):
        return [c for c in self.extra if kind is None or
                self.feat[c]["proc"] == kind]

    def summary(self):
        kinds = defaultdict(int)
        for c in self.extra:
            kinds[self.feat[c]["proc"]] += 1
        return {
            "pool": self.name, "main": len(self.main), "extra": len(self.extra),
            "proc_kinds": dict(kinds),
            "n_immediate_actions": sum(
                1 for c in self.main if self.feat[c]["immediate"]),
            "n_hand_self_special": sum(
                1 for c in self.main if self.feat[c]["hand_self_special"]),
            "n_normal_summonable": sum(
                1 for c in self.main if self.feat[c]["normal_summonable"]),
            "n_gy_triggers": sum(
                1 for c in self.main if self.feat[c]["gy_triggers"]),
            "n_search_actions": sum(
                1 for c in self.main if self.feat[c]["search_actions"]),
            "n_events": len(self.by_event), "n_ops": len(self.by_op),
        }
