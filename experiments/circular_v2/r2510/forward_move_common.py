"""Move application with branching choices for forward simulation."""
import itertools
import re
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import extra as EX, semantics as SM, state as ST

_TOKEN_CACHE = {}


def token_cid(cid):
    cid = int(cid)
    if cid in _TOKEN_CACHE:
        return _TOKEN_CACHE[cid]
    raw = C.raw_lua(cid) or ""
    m = re.search(r"CreateToken\s*\([^,]+,\s*(\d+)", raw)
    _TOKEN_CACHE[cid] = int(m.group(1)) if m else None
    return _TOKEN_CACHE[cid]


def useful_score(pool, cid):
    f = pool.feat(cid)
    s = 0
    if f["hand_actions"]:
        s += 4
    if f["gy_actions"]:
        s += 3
    if f["search_actions"] or f["dump_actions"]:
        s += 3
    if any(mv["op"] in ("summon_self", "summon_deck", "revive",
                        "special_summon_other", "special_summon")
           for a in f["actions"] for mv in a.get("moves") or ()):
        s += 2
    if f["normal_summonable"]:
        s += 1
    if any(a.get("tkind") == "summon" or a.get("tkind") == "event" or
           a.get("tkind") == "grave" for a in f["actions"]):
        s += 2
    if any(a.get("fusion") for a in f["actions"]):
        s += 3
    if f.get("self_grave_actions"):
        s += 1
    return s


def candidate_targets(pool, flt, st, opts, zone="DECK", cap=None, exclude=(),
                      monster_only=False):
    allc = [c for c in pool.query(flt or {}, zone=zone)
            if c not in set(int(x) for x in exclude or ()) and
            (not monster_only or C.is_monster(c))]
    cap = int(cap or opts.get("target_cap", 10))
    rows = sorted(allc, key=lambda c: (-useful_score(pool, c), c))
    chosen, sigs = [], set()
    for c in rows:
        sig = SM.action_signature(c)
        if sig in sigs and len(chosen) >= max(2, cap // 2):
            continue
        sigs.add(sig)
        chosen.append(c)
        if len(chosen) >= cap:
            break
    return {"all": allc, "chosen": chosen, "n_total": len(allc),
            "truncated": max(0, len(allc) - len(chosen))}


def _add_event(st, kind, cid=None, frm=None, to=None, by_effect=True,
               source=None, **kw):
    ev = {"kind": kind, "cid": int(cid) if cid is not None else None,
          "from_zone": frm, "to_zone": to, "by_effect": by_effect,
          "source_cid": source, "controller": "self"}
    ev.update(kw)
    st["events"].append(ev)


def _concrete_hand_choices(st, flt, exclude=()):
    got = ST.matching_in(st, "hand", flt or {}, exclude=exclude)
    return [v for k, v in got if k == "cid"]
