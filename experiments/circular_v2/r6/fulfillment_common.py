"""Helpers shared by real-engine fulfillment scenarios."""
from pathlib import Path

from .core import ensure_results, r6_cfg, write_json
from .continuation import Driver


def state_summary(snap):
    if snap is None:
        return None
    z0, z1 = snap["zones"]["0"], snap["zones"]["1"]
    return {
        "turn_count": snap.get("turn_count"), "phase": snap.get("phase"),
        "lp": snap.get("lp"),
        "our_field": [{"code": e["code"], "sequence": e["sequence"],
                       "disabled": e.get("disabled", False),
                       "overlays": [o["code"] for o in e.get("overlays", ())]}
                      for e in z0["mzone"]],
        "our_szone": [e["code"] for e in z0["szone"]],
        "our_hand": [e["code"] for e in z0["hand"]],
        "our_grave": [e["code"] for e in z0["grave"]],
        "our_removed": [e["code"] for e in z0["removed"]],
        "opp_field": [{"code": e["code"], "disabled": e.get("disabled", False)}
                      for e in z1["mzone"]],
        "opp_szone": [{"code": e["code"], "disabled": e.get("disabled", False)}
                      for e in z1["szone"]],
        "opp_hand": [e["code"] for e in z1["hand"]],
        "opp_grave": [e["code"] for e in z1["grave"]],
        "opp_removed": [e["code"] for e in z1["removed"]],
    }


def _out_summary(out):
    return {k: out.get(k) for k in
            ("ok", "reason", "code", "choice", "activations", "chain_negated",
             "chain_disabled", "chain_solved", "chain_offers", "prompt",
             "core_errors")} | {"state": state_summary(out.get("snapshot"))}


def run_single(name, deck_name, spec, opp_code, our_codes, root, corpus,
               picker=None, replay=None, source="controlled_reconstructed",
               our_prefixes=("chain", "activate", "yes"), notes="",
               query_counter=False, pre_inject=None):
    drv = Driver(spec, root, corpus)
    rec = {"id": name, "deck": deck_name, "source": source, "notes": notes,
           "opp_code": opp_code, "our_codes": list(our_codes)}
    try:
        if replay is not None:
            rr = drv.replay_prefix(replay)
            rec["replay"] = rr
            if not rr.get("ok"):
                return rec
        if pre_inject:
            rec["pre_inject"] = [drv.inject_add(*x) for x in pre_inject]
        if query_counter:
            rec["counters_before"] = drv.query_counters()
        end = drv.end_to_opp_main()
        rec["reached_opponent_main"] = end.get("ok")
        if not end.get("ok"):
            rec["end_error"] = end
            return rec
        out = drv.opponent_activate(opp_code, picker=picker,
                                    our_codes=our_codes,
                                    our_prefixes=our_prefixes)
        rec.update(_out_summary(out))
        if query_counter:
            rec["counters_after"] = drv.query_counters()
        return rec
    finally:
        drv.close()


def yes_picker(drv, p, raw):
    if p["name"] == "SELECT_YESNO":
        return next((c for c in raw if c["label"].startswith("yes")), None)
    return None


def yes_center_picker(drv, p, raw):
    if p["name"] in ("SELECT_YESNO", "SELECT_EFFECTYN"):
        return next((c for c in raw if c["label"].startswith("yes")), None)
    if p["name"] == "SELECT_PLACE":
        hit = next((c for c in raw if c["label"] == "place:0/4/2"), None)
        if hit:
            return hit
    return None


def max_cards_picker(drv, p, raw):
    if p["name"] == "SELECT_EFFECTYN":
        return next((c for c in raw if c["label"].startswith("yes")), None)
    if p["name"] == "SELECT_CARD" and p.get("max", 1) > 1:
        return max(raw, key=lambda c: len(c.get("cards") or ()))
    if p["name"] == "SELECT_CARD":
        return next((c for c in raw if "c88021907" in c["label"]), None)
    if p["name"] == "SELECT_OPTION":
        return raw[0]
    return None


def save_fulfillment(out):
    path = ensure_results() / "fulfillment.json"
    rec = write_json(path, out)
    out["written"] = rec
    return rec
