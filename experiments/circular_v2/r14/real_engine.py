"""Real-engine verification helpers for the R14 real-deck section."""
import json
from pathlib import Path

from ..r13.common import Ctx
from ..r13.exp_util import base_cfg, solvec, verify_brief


def _plan_summary(pl):
    brief = verify_brief(pl, replay=True, keep_record=False)
    return {
        "target_card": pl.get("target_card"),
        "target_effect": pl.get("target_effect"),
        "initial_hand_ids": list((pl.get("initial") or {}).get("hand_ids") or []),
        "schedule_ops": [
            {"turn": s.get("turn"), "op": s.get("op"), "card": s.get("card"),
             "target": [t.get("card") for t in (s.get("target") or [])],
             "chain": s.get("chain")}
            for s in (pl.get("schedule") or [])],
        "verification": brief,
        "explanation_zh": pl.get("explanation_zh"),
    }


def verify_witch_core():
    ctx = Ctx()
    cfg = base_cfg("D", max_nodes=600, time_limit=15.0, max_hand=4)
    plans, stats = solvec(ctx, 36458063, cfg, effect_id="e3", max_plans=4)
    pl = next((p for p in plans if 423585 in p["initial"].get("hand_ids", [])), None)
    if pl is None:
        return {"status": "search_not_found_or_budget", "budget": stats,
                "engine_verified": False}
    out = _plan_summary(pl)
    out["status"] = "engine_verified" if out["verification"]["levels"].get("L6") \
        else "engine_unverified"
    out["budget"] = stats
    return out


def verify_witch_substitute(sub_code):
    ctx = Ctx()
    cfg = base_cfg("D", max_nodes=600, time_limit=15.0, max_hand=4,
                   forbidden_cards={423585})
    plans, stats = solvec(ctx, 36458063, cfg, effect_id="e3", max_plans=8)
    pl = None
    for p in plans:
        if sub_code in p["initial"].get("hand_ids", []):
            pl = p
            break
    if pl is None:
        return {"substitute": sub_code, "status": "search_not_found_or_budget",
                "returned_plans": len(plans), "budget": stats,
                "engine_verified": False}
    out = _plan_summary(pl)
    out["substitute"] = sub_code
    out["status"] = "engine_verified" if out["verification"]["levels"].get("L6") \
        else "engine_unverified"
    out["returned_plans"] = len(plans)
    out["budget"] = stats
    return out


def load_saved_engine_evidence():
    base = Path(__file__).resolve().parents[1]
    out = {}
    p = base / "r11_results" / "deck_eval" / "deck_eval.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        out["r11_deck_eval"] = {
            "source": str(p.relative_to(base.parents[1])),
            "goal": d.get("goal"), "seeds": d.get("seeds"),
            "config": d.get("config"),
            "variants": {k: {kk: v.get(kk) for kk in
                             ("n", "verified", "rate", "ci95", "outcomes",
                              "mean_steps_verified")}
                         for k, v in (d.get("variants") or {}).items()},
        }
    p = base / "r9_results" / "generality" / "generality.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        out["r9_generality"] = {
            "source": str(p.relative_to(base.parents[1])),
            "deck": d.get("deck"), "deck_size": d.get("deck_size"),
            "available_route_count": d.get("available_route_count"),
            "unavailable_route_count": d.get("unavailable_route_count"),
            "known_r8_outcomes": d.get("known_r8_outcomes"),
        }
    p = base / "r13_results" / "generality.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        rows = []
        for r in d.get("rows") or []:
            cid = r.get("card") or r.get("target_card") or r.get("code")
            if cid in (36521307, 87804365, 13597785, 36458063):
                rows.append(r)
        out["r13_generality_rows"] = rows
    p = base / "r13_results" / "wuzhi_groups.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        out["r13_wuzhi_groups_keys"] = list(d.keys())
        out["r13_wuzhi_source"] = str(p.relative_to(base.parents[1]))
    return out
