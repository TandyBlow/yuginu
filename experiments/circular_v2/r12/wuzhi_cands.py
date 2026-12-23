"""Candidate aggregation helpers for the wuzhi discovery experiment."""
import json
from collections import defaultdict


def _cand_direct(cands, ev_keys):
    grouped = defaultdict(lambda: {"events": set(), "goals": [],
                                   "n_records": 0, "example": None})
    for c in cands:
        if c.get("kind") != "provider" or c.get("provider_side") != "opponent":
            continue
        if not c.get("satisfied"):
            continue
        if c.get("goal_key") not in ev_keys:
            continue
        p = c.get("provider") or {}
        key = (p.get("card_id"), p.get("effect_id"))
        rec = grouped[key]
        rec["events"].add(c["goal"].get("event") or
                          json.dumps(c["goal"].get("events")))
        rec["goals"].append(c["goal"].get("event") or
                            c["goal"].get("events"))
        rec["n_records"] += 1
        if rec["example"] is None:
            rec["example"] = {
                "card_id": p.get("card_id"), "card_name": p.get("card_name"),
                "effect_id": p.get("effect_id"),
                "provision": p.get("provision"),
                "requirement_brief": c.get("requirements"),
                "rule": c.get("rule"), "span": c.get("span"),
                "metrics": c.get("metrics")}
    out = []
    for (cid, eid), rec in sorted(grouped.items()):
        ex = rec["example"]
        out.append({
            "card_id": cid, "card_name": ex.get("card_name"),
            "effect_id": eid, "events": sorted(rec["events"]),
            "n_matched_goals": len(rec["goals"]),
            "provision": ex.get("provision"),
            "requirement_brief": ex.get("requirement_brief"),
            "rule": ex.get("rule"), "span": ex.get("span"),
            "metrics": ex.get("metrics")})
    return out


def _cand_transforms(cands, ev_keys):
    grouped = defaultdict(lambda: {"notes": set(), "records": []})
    for c in cands:
        if c.get("kind") not in ("transform", "transformed_provider"):
            continue
        if not c.get("satisfied"):
            continue
        if c.get("goal_key") not in ev_keys:
            continue
        tr = c.get("transform") or {}
        p = c.get("provider") or {}
        if c.get("kind") == "transform":
            key = ("transform", c["card_id"], c.get("effect_id"),
                   tr.get("moves_card"), tr.get("moves_effect"), tr.get("op"))
        else:
            key = ("transformed_provider", p.get("card_id"),
                   p.get("effect_id"), tr.get("card_id"),
                   tr.get("effect_id"), tr.get("op"))
        rec = grouped[key]
        rec["records"].append(c)
        for n in (c.get("metrics") or {}).get("notes") or ():
            rec["notes"].add(str(n))
    return list(grouped.values())


def _route_brief(r):
    return {
        "effect_id": r.get("effect_id"),
        "providers": r.get("providers"),
        "depth": r.get("depth"),
        "flags": {k: v for k, v in (r.get("flags") or {}).items()
                  if k.startswith("E")},
        "metrics": {k: (r.get("metrics") or {}).get(k) for k in (
            "hand_cards", "normal_summons", "special_summons", "tributes",
            "turns", "opponent_deck_dep", "opponent_specific_resource",
            "opponent_any_resource", "opponent_action", "opponent_choice")},
        "approximations": r.get("approximations"),
        "unverified_conditions": r.get("unverified_conditions"),
        "explanation_zh": r.get("explanation_zh"),
        "requirement_choices": [
            {"goal": q["goal"], "status": (q.get("chosen") or {}).get("status"),
             "provider": (q.get("chosen") or {}).get("provider"),
             "transform": (q.get("chosen") or {}).get("transform"),
             "assumption": (q.get("chosen") or {}).get("assumption")}
            for q in r.get("requirements") or ()],
    }
