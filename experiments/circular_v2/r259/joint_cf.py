"""Joint-pair engine verification and counterfactual check (split)."""
from experiments.circular_v2.r255 import compile_checks as CC
from experiments.circular_v2.r255 import compile_plan as CP
from experiments.circular_v2.r255 import deckbuild as DB

from . import engine_play as EP


def _vanilla_twin(cid):
    fillers = DB.neutral_fillers()
    return int(fillers[0]) if fillers else None


def _run_verify(deck, hand, plan, seed=7):
    env = CP._opp_env(plan)
    if env.get("error"):
        return {"ok": False, "stage": "external", "detail": env["error"]}
    checks = CC._checks(plan)
    out = EP.verify_steps(
        deck, hand, plan.get("steps") or (), checks=checks,
        opp_steps=env.get("opp_actions") or (),
        opp_hand=env.get("opp_hand") or (),
        opp_mzone=env.get("opp_mzone") or (),
        opp_szone=env.get("opp_szone") or (),
        opp_deck=env.get("opp_deck"), seed=seed, label="joint")
    return {"ok": bool(out["ok"]), "stage": "engine",
            "checks": out["checks"], "checks_all": out["checks_all"],
            "mismatch": out["mismatch"], "error": out.get("error"),
            "core_errors": out.get("core_errors"),
            "trace_n": len(out.get("trace") or ()),
            "events_n": len(out.get("events") or ()),
            "zones": out.get("zones"), "final": out.get("final")}


def _counterfactual(deck, hand, plan, key_cid, seed=7):
    """Replace tactic B's key card with a no-effect normal twin in deck+hand."""
    twin = _vanilla_twin(key_cid)
    if twin is None:
        return {"confirmed": False, "reason": "no_neutral_filler"}
    deck2 = {"main": [twin if int(c) == int(key_cid) else int(c)
                      for c in deck["main"]],
             "extra": list(deck["extra"]), "side": []}
    hand2 = [twin if int(c) == int(key_cid) else int(c) for c in hand]
    if twin not in deck2["main"]:
        return {"confirmed": False, "reason": "key_not_in_deck"}
    res = _run_verify(deck2, hand2, plan, seed=seed)
    return {"confirmed": not res["ok"], "twin": twin,
            "replaced": int(key_cid),
            "cf_ok": res["ok"],
            "cf_mismatch": (res.get("mismatch") or {}).get("reason"),
            "cf_checks": res.get("checks")}
