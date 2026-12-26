"""Starter detection and pool-local universe construction for planning."""
import hashlib
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C

from .poolindex import EVENT_OF_OP

OPS_W = {"search": 5, "revive": 4, "summon_self": 4, "summon_deck": 4,
         "destroy": 3, "draw": 3, "set_szone": 2, "summon_from_hand": 3,
         "send_to_grave": 2, "special_summon_other": 3, "discard_effect": 2}
MOVE_OPS = ("search", "send_to_grave", "summon_deck", "revive",
            "summon_self", "summon_from_hand", "destroy", "draw",
            "set_szone", "special_summon_other", "discard_effect", "to_hand")
PRODUCE_EVENTS = ("TO_GRAVE", "SUMMON_SUCCESS", "SPSUMMON_SUCCESS",
                  "DESTROYED", "SEARCHED", "TO_HAND", "REMOVED",
                  "RELEASED", "LEAVE_FIELD", "BE_MATERIAL", "SSET", "DRAW")


def _h(*parts):
    raw = ":".join(str(p) for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _upper(xs):
    return [str(x).upper() for x in (xs or ())]


def starter_score(feat):
    score, imm = 0, False
    for a in feat["actions"]:
        if a.get("tkind") is None and not a.get("external") and \
                (a.get("moves") or a.get("costs")):
            imm = True
            score += sum(OPS_W.get(str(m.get("op")), 0)
                         for m in a.get("moves") or ())
        if a.get("tkind") in ("summon", "grave") and a.get("self_trigger"):
            score += 1
    trig = score > 0 and not imm
    return score, imm, trig


def starter_candidates(index, limit=60, include_triggers=False):
    rows = []
    for cid in index.main:
        f = index.feat[cid]
        score, imm, trig = starter_score(f)
        if not (imm or f["hand_self_special"] or
                (include_triggers and trig)):
            continue
        if score == 0 and not (f["hand_self_special"] and f["actions"]):
            continue
        s = score + (1 if f["hand_self_special"] else 0)
        rows.append((cid, s, imm, trig))
    rows.sort(key=lambda x: (-x[1], _h(index.name, "starter", x[0])))
    return rows[:int(limit)] if limit else rows


def starter_in_plan(plan, starter):
    """True when the starter physically participates in the plan."""
    starter = int(starter)
    for s in plan.get("steps") or ():
        if s.get("card") is not None and int(s["card"]) == starter:
            return True
        for c in s.get("costs") or ():
            if c.get("cid") is not None and int(c["cid"]) == starter:
                return True
        for key in ("targets", "search", "materials", "discard"):
            if any(int(x) == starter for x in (s.get(key) or ())
                   if x not in (None, 0)):
                return True
    for o in plan.get("outcomes") or ():
        if o.get("card") is not None and int(o["card"]) == starter:
            return True
        for mv in o.get("moves") or ():
            if mv.get("target") is not None and int(mv["target"]) == starter:
                return True
    return False


def plan_priority(plan):
    ext = 1 if (plan.get("external") or ()) else 0
    return (ext, len(plan.get("hand_init") or ()),
            -len(plan.get("payoffs") or ()), len(plan.get("steps") or ()))


def build_universe(index, starter, max_size=48):
    """Ordered pool-restricted planning universe around a starter card."""
    f = index.feat.get(starter) or {}
    direct, listeners, extras, bodies, gy, supports = [], [], [], [], [], []
    seen = {int(starter)}

    def add(bucket, cids, cap=None):
        n = 0
        for c in cids:
            c = int(c)
            if c in seen or c not in index.feat:
                continue
            seen.add(c)
            bucket.append(c)
            n += 1
            if cap and n >= cap:
                break

    produced = set()
    for a in f.get("actions") or ():
        for mv in a.get("moves") or ():
            op = str(mv.get("op"))
            flt = mv.get("filter") or {}
            fr = _upper(mv.get("from"))
            if op in MOVE_OPS and flt:
                if "EXTRA" in fr:
                    add(direct, index.query(flt, extra=True, main=False))
                else:
                    add(direct, index.query(flt, main=True, extra=False))
            produced.update(EVENT_OF_OP.get(op, ()))
            if op == "special_summon" and mv.get("self"):
                produced.update(["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"])
        produced.update(str(e) for e in (a.get("events") or ()))
        for c in a.get("costs") or ():
            zones = _upper(c.get("zones"))
            flt = c.get("filter") or {}
            if flt and ("HAND" in zones or "DECK" in zones):
                add(supports, index.query(flt, main=True, extra=False), cap=8)
            if "HAND" in zones or "GRAVE" in zones:
                produced.update(["TO_GRAVE", "LEAVE_FIELD"])
    for ev in sorted(produced):
        add(listeners, index.cards_with_event(ev, main_only=True), cap=16)
    # GY trigger cards are the classic "payoff" of deck-to-GY starters
    if "TO_GRAVE" in produced:
        gy = [c for c in index.main if index.feat[c]["gy_triggers"]][:12]
        add(listeners, gy)
    # extra targets that starter materials can make
    for cid in index.extra:
        f2 = index.feat[cid]
        spec = f2.get("proc_spec") or {}
        kind = f2.get("proc")
        ok = False
        if kind == "xyz" and C.level(starter) == spec.get("level") and \
                index.matches(starter, spec.get("filter") or {}):
            ok = True
        elif kind == "link" and index.matches(starter, spec.get("filter") or {}):
            ok = True
        elif kind == "synchro" and C.is_tuner(starter) and \
                index.matches(starter, spec.get("filter") or {}):
            ok = True
        if ok:
            extras.append(cid)
    add(extras, extras, cap=10)
    # hand self-summon bodies and playable normal summons (extenders)
    add(bodies, [c for c in index.main if index.feat[c]["hand_self_special"]],
        cap=10)
    add(bodies, [c for c in index.main if index.feat[c]["normal_summonable"]
                 and index.feat[c]["actions"]], cap=10)
    # one-hop targets of top listeners
    hop = []
    for c in listeners[:10]:
        for a in index.feat[c]["actions"]:
            for mv in a.get("moves") or ():
                flt = mv.get("filter") or {}
                if flt and "DECK" in _upper(mv.get("from")):
                    hop.extend(index.query(flt, main=True, extra=False))
    add(hop, hop, cap=8)
    order = [int(starter)] + direct + extras + listeners + gy + bodies + \
        supports + hop
    truncated = len(order) > max_size or len(seen) > max_size
    order = [int(starter)] + [c for c in order[1:] if c != int(starter)][:max_size - 1]
    return order, {"starter": int(starter), "direct": len(direct),
                   "listeners": len(listeners), "extras": len(extras),
                   "gy": len(gy), "bodies": len(bodies),
                   "supports": len(supports), "hop": len(hop),
                   "truncated": truncated, "size": len(order)}


from .universe_enablers import enabled_by  # noqa
