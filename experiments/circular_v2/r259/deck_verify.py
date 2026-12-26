"""Deck-level natural-hand analysis and in-deck engine verification."""
import random
from collections import Counter

from experiments.circular_v2.r255 import compile_checks as CC
from experiments.circular_v2.r255 import compile_plan as CP

from . import composition_rel as CR, engine_play as EP, handeval as HE, joint as JT

CLASSES = ("engine_verified_line", "static_line_unverified",
           "starter_no_line", "usable_utility_only", "brick",
           "engine_failure", "starter_resource_or_semantic",
           "no_starter_combo_works")


def natural_hand(deck_arr, required, seed=7, hand_size=5):
    """Legal natural hand: required multiset plus seeded random deck cards."""
    deck = Counter(int(c) for c in deck_arr)
    req = Counter(int(c) for c in required)
    if any(deck[c] < n for c, n in req.items()):
        return None
    rest = deck - req
    need = hand_size - sum(req.values())
    if need < 0:
        return None
    pool = []
    for c in sorted(rest):
        pool.extend([c] * rest[c])
    rng = random.Random(int(seed))
    fill = rng.sample(pool, need) if need > 0 else []
    return list(req.elements()) + fill


def _replay(deck, hand, plan, steps, seed=7, label=""):
    env = CP._opp_env(plan)
    if env.get("error"):
        return {"ok": False, "stage": "external", "error": env["error"]}
    checks = CC._checks(plan)
    out = EP.verify_steps(
        deck, hand, steps, checks=checks,
        opp_steps=env.get("opp_actions") or (),
        opp_hand=env.get("opp_hand") or (),
        opp_mzone=env.get("opp_mzone") or (),
        opp_szone=env.get("opp_szone") or (),
        opp_deck=env.get("opp_deck"), seed=seed, label=label)
    return {"ok": bool(out["ok"]), "stage": "engine",
            "executed": out["executed"],
            "checks_ok": all((out["checks"] or {}).values()),
            "checks": out["checks"],
            "mismatch": (out["mismatch"] or {}).get("reason"),
            "mismatch_detail": out["mismatch"],
            "error": out.get("error"),
            "core_errors": out.get("core_errors"),
            "events_n": len(out.get("events") or ()),
            "trace": [(t.get("prompt"), t.get("label"), t.get("note"))
                      for t in (out.get("trace") or ())],
            "zones": out.get("zones"), "final": out.get("final")}


def verify_tactic_in_deck(deck, tactic, seed=7):
    plan = tactic.get("plan") or {}
    steps = plan.get("steps") or ()
    hand = natural_hand(deck["main"], plan.get("hand_init") or [], seed=seed)
    if hand is None:
        return {"ok": False, "stage": "hand", "error": "not_in_deck"}
    res = _replay(deck, hand, plan, steps, seed=seed,
                  label=tactic.get("id"))
    res["hand"] = hand
    res["tactic"] = tactic.get("id")
    return res


def _req_fits(deck, req_main, req_extra):
    m = Counter(int(c) for c in deck["main"])
    x = Counter(int(c) for c in deck["extra"])
    for c, n in (req_main or {}).items():
        if m[int(c)] < int(n):
            return False, "main_missing:%s" % c
    for c, n in (req_extra or {}).items():
        if x[int(c)] < int(n):
            return False, "extra_missing:%s" % c
    return True, None


def verify_pair_in_deck(deck, ta, tb, index=None, seed=7):
    ea = CR.tactic_effect(ta, index=index)
    eb = CR.tactic_effect(tb, index=index)
    ma, xa = JT._counts(ta)
    mb, xb = JT._counts(tb)
    attempts = []
    for cand in JT.combo_candidates(ta, tb, ea, eb, index=index):
        if not cand["orders"]:
            attempts.append({"kind": cand["kind"], "skipped": "hopt_conflict"})
            continue
        if cand["kind"].startswith("supply"):
            req_main = Counter({c: max(ma[c], mb[c]) for c in set(ma) | set(mb)})
            req_extra = Counter({c: max(xa[c], xb[c])
                                 for c in set(xa) | set(xb)})
        else:
            req_main, req_extra = ma + mb, xa + xb
        ok, why = _req_fits(deck, req_main, req_extra)
        if not ok:
            attempts.append({"kind": cand["kind"], "skipped": why})
            continue
        hand_req = sorted(cand["hand"].elements())
        hand = natural_hand(deck["main"], hand_req, seed=seed)
        if hand is None:
            attempts.append({"kind": cand["kind"], "skipped": "hand_not_in_deck"})
            continue
        plan = JT._merge_plans(ta["plan"], tb["plan"])
        for o0, o1 in cand["orders"]:
            steps = list((ta, tb)[o0]["plan"].get("steps") or ()) + \
                list((ta, tb)[o1]["plan"].get("steps") or ())
            res = _replay(deck, hand, plan, steps, seed=seed,
                          label="joint:%s+%s" % (ta.get("id"), tb.get("id")))
            att = {"kind": cand["kind"], "order": [o0, o1], "hand": hand,
                   "ok": res["ok"], "mismatch": res.get("mismatch"),
                   "checks_ok": res.get("checks_ok")}
            attempts.append(att)
            if res["ok"]:
                return {"ok": True, "kind": cand["kind"], "order": [o0, o1],
                        "hand": hand, "checks": res.get("checks"),
                        "attempts": attempts}
    return {"ok": False, "attempts": attempts}


def classify_hands(deck_arr, tactics, index=None, n_hands=200, seed=259,
                   verified_ids=(), failed_ids=(), joint_records=()):
    hands = HE.sample_hands(deck_arr, n=n_hands, seed=seed)
    util = HE.utility_cards(index)
    ext = HE.extender_cards(index)
    out = Counter()
    records = []
    for h in hands:
        en = HE.hand_enables(h, tactics)
        joint_hit = []
        for jr in joint_records or ():
            hneed = set(jr.get("hand") or ())
            if hneed and all(h.get(c, 0) >= 1 for c in hneed):
                joint_hit.append(jr.get("pair"))
        in_hand = set(h)
        has_util = bool(in_hand & util)
        has_ext = bool(in_hand & ext)
        if en:
            if any(t in verified_ids for t in en):
                cls = "engine_verified_line"
            elif any(t in failed_ids for t in en):
                cls = "starter_resource_or_semantic"
            else:
                cls = "static_line_unverified"
        else:
            if has_util:
                cls = "usable_utility_only"
            elif has_ext:
                cls = "starter_no_line"
            else:
                cls = "brick"
        rec = {"hand": dict(h), "enabled": en, "joint": joint_hit,
               "utility": sorted(in_hand & util),
               "extender": sorted(in_hand & ext), "class": cls}
        out[cls] += 1
        records.append(rec)
    return {"n_hands": n_hands, "counts": dict(out), "records": records,
            "probabilities": {k: v / n_hands for k, v in out.items()}}


def summarize_verification(tactic_results, pair_results):
    return {
        "tactic_ok": sum(1 for r in tactic_results if r.get("ok")),
        "tactic_fail": sum(1 for r in tactic_results if not r.get("ok")),
        "pair_ok": sum(1 for r in pair_results if r.get("ok")),
        "pair_fail": sum(1 for r in pair_results if not r.get("ok")),
    }
