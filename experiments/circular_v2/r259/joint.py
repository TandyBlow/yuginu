"""Join two tactics into one engine-executable plan and counterfactually test it."""
from collections import Counter

from experiments.circular_v2.r255 import deckbuild as DB

from . import composition_rel as CR
from .joint_cf import _counterfactual, _run_verify, _vanilla_twin  # noqa


def _merge_plans(pa, pb):
    plan = {"steps": list(pa.get("steps") or ()) + list(pb.get("steps") or ()),
            "outcomes": list(pa.get("outcomes") or ()) +
            list(pb.get("outcomes") or ()),
            "payoffs": sorted(set(pa.get("payoffs") or ()) |
                              set(pb.get("payoffs") or ())),
            "zones": {}}
    for src in (pa, pb):
        for z, m in (src.get("zones") or {}).items():
            plan["zones"].setdefault(z, {}).update(m or {})
    ext, seen = [], set()
    for src in (pa, pb):
        for e in src.get("external") or ():
            k = repr(sorted(e.items())) if isinstance(e, dict) else repr(e)
            if k not in seen:
                seen.add(k)
                ext.append(e)
    if ext:
        plan["external"] = ext
    return plan


def _normal_conflict(pa, pb):
    na = sum(1 for s in pa.get("steps") or ()
             if s.get("op") == "normal_summon")
    nb = sum(1 for s in pb.get("steps") or ()
             if s.get("op") == "normal_summon")
    return na + nb > 1


def _counts(t):
    si = t.get("slots_info") or {}
    return (Counter({int(k): int(v) for k, v in
                     (si.get("required_main") or {}).items()}),
            Counter({int(k): int(v) for k, v in
                     (si.get("required_extra") or {}).items()}))


def combo_candidates(ta, tb, ea, eb, index=None):
    """Possible ways to run A and B jointly (same hand / supply / zone feed)."""
    out = []
    ha = Counter(int(c) for c in (ea.get("hand_need") or ()))
    hb = Counter(int(c) for c in (eb.get("hand_need") or ()))
    a_hand_out = {p["cid"] for p in ea["produces"]
                  if p.get("zone") == "HAND" and p.get("cid") is not None}
    b_hand_out = {p["cid"] for p in eb["produces"]
                  if p.get("zone") == "HAND" and p.get("cid") is not None}
    feed_ab = sorted((a_hand_out & set(hb)) - set(ha))
    feed_ba = sorted((b_hand_out & set(ha)) - set(hb))
    shared = set(ha) & set(hb)
    hopt_conflict = False
    if index is not None:
        for c in shared:
            acts = (index.feat.get(c) or {}).get("actions") or ()
            if any(a.get("hopt") for a in acts):
                hopt_conflict = True
    for c in feed_ab:
        h = ha + hb
        h[c] -= 1
        out.append({"kind": "supply_A_to_B", "hand": h, "split": c,
                    "orders": [(0, 1)]})
    for c in feed_ba:
        h = ha + hb
        h[c] -= 1
        out.append({"kind": "supply_B_to_A", "hand": h, "split": c,
                    "orders": [(1, 0)]})
    if not hopt_conflict and not _normal_conflict(ta.get("plan") or {},
                                                  tb.get("plan") or {}):
        out.append({"kind": "same_hand", "hand": ha + hb, "split": None,
                    "orders": [(0, 1), (1, 0)]})
    if not out and hopt_conflict:
        out.append({"kind": "hopt_conflict", "hand": ha + hb, "split": None,
                    "orders": []})
    return out


def _build(ta, tb, ea, eb, cand):
    ma, xa = _counts(ta)
    mb, xb = _counts(tb)
    if cand["kind"].startswith("supply"):
        req_main = Counter({c: max(ma[c], mb[c])
                            for c in set(ma) | set(mb)})
        req_extra = Counter({c: max(xa[c], xb[c])
                             for c in set(xa) | set(xb)})
    else:
        req_main = ma + mb
        req_extra = xa + xb
    hand = sorted(cand["hand"].elements())
    if len(hand) > 5:
        return None, "hand_too_large:%d" % len(hand)
    if any(n > DB.MAX_COPIES for n in req_main.values()):
        return None, "copy_limit"
    if any(n > DB.MAX_COPIES for n in req_extra.values()):
        return None, "extra_copy_limit"
    if sum(req_extra.values()) > DB.EXTRA_MAX:
        return None, "extra_too_large"
    try:
        deck, _ = DB.build_deck(req_main, req_extra)
    except ValueError as exc:
        return None, "deck_build:%s" % exc
    try:
        w_hand, _ = DB.deal_hand(deck, hand)
    except ValueError as exc:
        return None, "hand_deal:%s" % exc
    plan = _merge_plans(ta["plan"], tb["plan"])
    plan["hand_init"] = hand
    return {"deck": deck, "hand": w_hand, "plan": plan,
            "req_main": dict(req_main), "req_extra": dict(req_extra)}, None


def verify_pair(ta, tb, seed=7, counterfactual=True, index=None):
    """Try joint executions of A and B; return the first engine-verified one."""
    ea = CR.tactic_effect(ta, index=index)
    eb = CR.tactic_effect(tb, index=index)
    attempts = []
    for cand in combo_candidates(ta, tb, ea, eb, index=index):
        if not cand["orders"]:
            attempts.append({"kind": cand["kind"], "skipped": "hopt_conflict"})
            continue
        built, why = _build(ta, tb, ea, eb, cand)
        if built is None:
            attempts.append({"kind": cand["kind"], "skipped": why})
            continue
        for o0, o1 in cand["orders"]:
            steps = list((ta, tb)[o0]["plan"].get("steps") or ()) + \
                list((ta, tb)[o1]["plan"].get("steps") or ())
            plan = dict(built["plan"])
            plan["steps"] = steps
            res = _run_verify(built["deck"], built["hand"], plan, seed=seed)
            att = {"kind": cand["kind"], "order": [o0, o1],
                   "hand": built["plan"]["hand_init"],
                   "ok": res["ok"],
                   "mismatch": (res.get("mismatch") or {}).get("reason")}
            if res["ok"]:
                key = tb.get("starter")
                named = (tb.get("cards") or {}).get("named") or []
                if key is None or key not in built["deck"]["main"]:
                    mains = [c for c in named
                             if c in built["deck"]["main"]]
                    key = mains[0] if mains else None
                cf = None
                if counterfactual and key is not None:
                    cf = _counterfactual(built["deck"], built["hand"],
                                         plan, key, seed=seed)
                att["counterfactual"] = cf
                att["checks"] = res.get("checks")
                att["checks_all"] = res.get("checks_all")
                att["evidence"] = "S5" if (cf and cf.get("confirmed")) \
                    else "S4"
                att["req_main"] = built["req_main"]
                att["req_extra"] = built["req_extra"]
                att["deck"] = built["deck"]
                att["plan"] = plan
                att["seed"] = seed
                attempts.append(att)
                return {"ok": True, "attempts": attempts, **att}
            attempts.append(att)
    return {"ok": False, "attempts": attempts}
