"""Structured tactic T=(G,H,D,E,C,R,A), slot feasibility and plan binding."""
import copy
import json
from collections import Counter

from . import filters as FL

SATISFIED = "SATISFIED"
SATISFIED_ASSUMED = "SATISFIED_WITH_ASSUMPTIONS"
VIOLATED = "VIOLATED"
UNKNOWN = "UNKNOWN_SEMANTICS"
NEEDS_SOLVER = "NEEDS_SOLVER"
ENGINE_VERIFIED = "ENGINE_VERIFIED"
ENGINE_REJECTED = "ENGINE_REJECTED"


def named(slot, zone, cid):
    return {"slot": slot, "zone": zone, "k": "named", "cid": int(cid)}


def match(slot, zone, filters, role=""):
    fs = [f for f in filters or () if f]
    return {"slot": slot, "zone": zone, "k": "match", "filters": fs,
            "role": role}


def slot_matches(s, cid):
    if s.get("k") == "named":
        return int(cid) == int(s["cid"])
    return FL.match_filters(int(cid), s.get("filters"))


def slot_key(s):
    if s.get("k") == "named":
        return ["named", int(s["cid"])]
    return ["match", json.dumps(s.get("filters") or [], sort_keys=True,
                                ensure_ascii=False)]


def assign_slots(slots, counts):
    """Assign distinct physical cards from counts to slots.

    Returns (assignment, unmatched_slots)."""
    if not slots:
        return {}, []
    avail = {int(c): int(n) for c, n in counts.items() if int(n) > 0}
    order = sorted(slots, key=lambda s: (0 if s.get("k") == "named" else 1,
                                          len(slot_key(s)[1]) if s.get("k") != "named" else 0))
    chosen = {}

    def bt(i):
        if i == len(order):
            return True
        s = order[i]
        cands = [c for c, n in avail.items() if n > 0 and slot_matches(s, c)]
        if s.get("k") != "named":
            cands.sort(key=lambda c: (0 if FL.normal_summonable(c) else 1, c))
        for c in cands:
            avail[c] -= 1
            chosen[s["slot"]] = c
            if bt(i + 1):
                return True
            avail[c] += 1
            chosen.pop(s["slot"], None)
        return False

    if bt(0):
        return chosen, []
    # report slots that individually lack any card
    unmatched = [s["slot"] for s in slots
                 if not any(slot_matches(s, c) for c in avail)]
    return None, unmatched or [s["slot"] for s in slots]


def _cnt(x):
    if isinstance(x, dict):
        return Counter({int(k): int(v) for k, v in x.items()})
    return Counter(int(c) for c in (x or ()))


def _state_ok(tactic, state):
    st = state or {}
    req = tactic.get("S") or {}
    reasons = []
    if int(tactic.get("R", {}).get("normal_summons") or 0) > 0 and \
            st.get("normal_used"):
        reasons.append({"kind": "normal_used"})
    for z in ("field", "grave", "szone"):
        need = Counter(req.get(z) or {})
        have = Counter(st.get(z) or ())
        for c, n in need.items():
            if have.get(c, 0) < n:
                reasons.append({"kind": "state_missing", "zone": z, "cid": c,
                                "need": n, "have": have.get(c, 0)})
    return reasons


def feasible(tactic, deck, hand, state=None, extra=None, engine=None):
    """Return status + reasons + slot assignment for a compiled tactic."""
    deck_c = _cnt(deck)
    hand_c = _cnt(hand)
    reasons = []
    if any(n > deck_c.get(c, 0) for c, n in hand_c.items()):
        return {"status": VIOLATED, "reasons": [{"kind": "hand_exceeds_deck"}],
                "assignment": None, "tactic_id": tactic.get("id")}
    reasons += _state_ok(tactic, state)
    h_assign, h_un = assign_slots(tactic.get("H") or [], hand_c)
    if h_assign is None:
        reasons.append({"kind": "hand_missing", "slots": h_un})
    rem = deck_c - hand_c
    d_assign, d_un = assign_slots(tactic.get("D") or [], rem)
    if d_assign is None:
        reasons.append({"kind": "deck_missing", "slots": d_un,
                        "deck_remaining": sum(rem.values())})
    e_slots = tactic.get("E") or []
    e_assign, e_un = ({}, [])
    if e_slots:
        if extra is None:
            reasons.append({"kind": "extra_unknown"})
        else:
            e_assign, e_un = assign_slots(e_slots, _cnt(extra))
            if e_assign is None:
                reasons.append({"kind": "extra_missing", "slots": e_un})
    if reasons:
        status = VIOLATED
        kinds = {r["kind"] for r in reasons}
        if "extra_unknown" in kinds and len(kinds) == 1:
            status = UNKNOWN
        return {"status": status, "reasons": reasons, "assignment": None,
                "tactic_id": tactic.get("id")}
    assignment = dict(h_assign)
    assignment.update(d_assign)
    assignment.update(e_assign)
    assumptions = tactic.get("R", {}).get("assumptions") or []
    status = SATISFIED_ASSUMED if assumptions else SATISFIED
    if engine == "pass":
        status = ENGINE_VERIFIED
    elif engine == "reject":
        status = ENGINE_REJECTED
    return {"status": status, "reasons": [],
            "assignment": assignment, "tactic_id": tactic.get("id"),
            "hand_left": sum(hand_c.values()) - len(tactic.get("H") or []),
            "deck_left": sum(rem.values()) - len(tactic.get("D") or [])}


def feasible_any(tactics, deck, hand, state=None, extra=None):
    out = []
    for t in tactics:
        r = feasible(t, deck, hand, state=state, extra=extra)
        out.append(r)
    ok = [r for r in out if r["status"] not in (VIOLATED, ENGINE_REJECTED)]
    if ok:
        best = sorted(ok, key=lambda r: (0 if r["status"] == ENGINE_VERIFIED
                                         else 1, r["tactic_id"] or ""))[0]
        return {"status": best["status"], "matched": best,
                "attempts": out}
    return {"status": VIOLATED, "matched": None, "attempts": out}


def condition_key(tactic):
    parts = {"goal": tactic.get("goal") or {},
             "H": sorted(slot_key(s) for s in tactic.get("H") or []),
             "D": sorted(slot_key(s) for s in tactic.get("D") or []),
             "E": sorted(slot_key(s) for s in tactic.get("E") or []),
             "R": {"normal_summons": tactic.get("R", {}).get("normal_summons"),
                   "locks": tactic.get("R", {}).get("locks") or []}}
    return json.dumps(parts, sort_keys=True, ensure_ascii=False)


def _subst(obj, assignment):
    if isinstance(obj, str) and obj.startswith("@"):
        return assignment[obj[1:]]
    if isinstance(obj, list):
        return [_subst(x, assignment) for x in obj]
    if isinstance(obj, dict):
        return {k: _subst(v, assignment) for k, v in obj.items()}
    return obj


def bind_plan(tactic, assignment):
    """Instantiate the plan template with concrete card IDs."""
    steps = _subst(copy.deepcopy(tactic["A"]["steps"]), assignment)
    out = {"steps": steps, "target": tactic["A"].get("target"),
           "hand_req": {},
           "plan_hash": None}
    for s in tactic.get("H") or []:
        c = int(assignment[s["slot"]])
        out["hand_req"][str(c)] = out["hand_req"].get(str(c), 0) + 1
    return out
