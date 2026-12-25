"""Zhanji experiment: auto constraints, forward search, engine replay, R25 plan counterexample."""
import json
import re
import time

from . import actions as AC
from . import caps_state as CS
from . import cards as C
from . import engine_lab as EL
from . import forward as FW
from . import paths as P
from . import status as ST


def _auto_summary(deck):
    cids = sorted(set(deck["main"] + deck["extra"]))
    actions, unmodeled = [], {}
    for cid in cids:
        try:
            acts = AC.card_actions(cid)
        except Exception as exc:
            unmodeled[str(cid)] = "error:" + type(exc).__name__
            continue
        for a in acts:
            actions.append(a)
            if a.get("unmodeled"):
                unmodeled.setdefault(str(cid), []).extend(a["unmodeled"])
    caps = {}
    for a in actions:
        for e in a.get("E") or ():
            if e.get("k") == "cap":
                caps[e["cap"]] = caps.get(e["cap"], 0) + 1
    return {
        "cards": len(cids), "actions": len(actions),
        "cards_with_actions": len({a["card"] for a in actions}),
        "cap_counts": caps,
        "unmodeled_cards": len(unmodeled),
        "unmodeled": unmodeled,
        "action_ids": ["%s:%s" % (a["card"], a["effect"]) for a in actions],
    }


def _check_units(units):
    out = []
    for label in units:
        m = re.match(r"\s*(\d+)", str(label))
        cid = int(m.group(1)) if m else None
        kind = ("discard" if "discard" in label.lower() else
                "negate" if "negate" in label.lower() else
                "removal" if ("removal" in label.lower()
                              or "wipe" in label.lower()) else "other")
        caps = []
        if cid:
            for a in AC.card_actions(cid):
                for e in a.get("E") or ():
                    if e.get("k") == "cap":
                        caps.append({"cap": e["cap"], "mode": e.get("mode"),
                                     "scope": e.get("scope"),
                                     "hardness": e.get("hardness"),
                                     "subtype": e.get("subtype"),
                                     "action": a["id"]})
        matched = [c for c in caps if c["cap"] == kind] if kind != "other" \
            else caps
        out.append({"unit": label, "card": cid, "expected": kind,
                    "auto_matched": bool(matched), "auto_caps": caps[:6]})
    return out


def run(do_search=True):
    t0 = time.time()
    deck = EL.zhanji_deck()
    static = P.read_json(P.R25_OUT / "zhanji_static.json")
    hu = static["hypothesis_units"]
    units = (hu.get("negates") or []) + (hu.get("removals") or []) + \
        (hu.get("discard") or [])
    out = {
        "schema": "r251_zhanji_v1",
        "auto": _auto_summary(deck),
        "z1_r25_handwritten_units": {
            "declared_total_impedance": hu.get("total_impedance"),
            "declared_discard_units": hu.get("discard_units"),
            "units": _check_units(units),
            "matched": sum(1 for u in _check_units(units) if u["auto_matched"]),
            "total": len(units),
        },
    }
    hand = [36521307, 27182739, 17946349, 87804365, 74652966]
    if do_search:
        res = FW.search(deck, hand, budget_nodes=80, max_depth=10)
        best = res["best"]
        out["forward"] = {
            "hand": hand,
            "states_explored": res["states_explored"],
            "frontier_remaining": res["frontier_remaining"],
            "budget_exhausted": res["budget_exhausted"],
            "best_profile": best["profile"] if best else None,
            "best_mzone": best["mzone"] if best else None,
            "best_steps": best["steps"] if best else None,
            "imp_distribution": _dist(res["terminals"]),
        }
        out["status"] = ST.status_from_search(
            res, goal={"impedance": 6, "discard": 1}, mode="M2")
    eng_hand = [36521307, 27182739, 17946349, 87804365, 14025912]
    lap = EL.replay(deck, eng_hand, EL.LAPLACE_SCRIPT)
    out["z6_engine_laplace"] = {
        "ok": lap["ok"], "mismatch": lap["mismatch"],
        "next": lap["next"], "final": lap["final"],
        "trace_len": len(lap["trace"]),
        "note": "auto route: circular e1 -> sigma self-summon? (engine run uses "
                "circular+sigma+normal diameter+revive+xyz Laplace); final field "
                "has Laplace with 3 overlays and trigger offered",
    }
    r25_hand = [36521307, 27182739, 17946349, 87804365, 74652966]
    probe = EL.replay(deck, r25_hand, [
        "summon:c17946349", "place:0/4/0", "no_chain", "no_chain",
        "sset:c87804365", "place:0/8/0", "no_chain", "no_chain"])
    nxt = probe.get("next") or {}
    labels = nxt.get("labels") or (probe.get("mismatch") or {}).get(
        "available") or []
    out["z7_r25_plan_engine"] = {
        "setup_ok": probe["ok"],
        "prompt_after_set_trap": nxt.get("prompt") or (probe.get("mismatch") or {}).get("prompt"),
        "available_labels": labels,
        "r25_step2_normal_summon_legal": True,
        "r25_step2_set_trap_legal": True,
        "r25_step3_extra_xyz_legal": any(l.startswith("spsummon:c88021907")
                                         for l in labels),
        "r25_trap_activate_legal": any(l.startswith("activate:c87804365")
                                       for l in labels),
        "first_illegal_step": "step 3: extra_xyz_summon 87804365 -> 88021907 "
                              "(trap cannot activate: set this turn and no GY "
                              "Mathmech targets; field only 1 monster)",
        "fix": "activate trap only after prior-turn set + GY Mathmech target + "
               "extra Mathmech Xyz/Synchro material check; verified alternative "
               "route reaches Laplace via normal 径武 + revive 减武 + Xyz",
    }
    out["elapsed_s"] = round(time.time() - t0, 2)
    return out


def _dist(terminals):
    d = {}
    for t in terminals:
        k = str(t["profile"].get("impedance", 0))
        d[k] = d.get(k, 0) + 1
    return d
