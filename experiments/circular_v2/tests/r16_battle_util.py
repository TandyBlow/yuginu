"""Shared cached battle-scenario runner for R16 pytest modules."""
from functools import lru_cache

from experiments.circular_v2.r16.battle_runner import run_directed
from experiments.circular_v2.r16.battle_scenarios import build_cases

_CASES = build_cases()


@lru_cache(maxsize=None)
def _run(name, mode="v2"):
    cfg = _CASES[name]
    return run_directed(
        cfg["spec"], cfg["policy"], opp_policy=cfg.get("opp_policy"),
        prefix=cfg.get("prefix", ()), name=name, stop_fn=cfg.get("stop"),
        max_prompts=cfg.get("max_prompts", 300), max_turns=cfg.get("max_turns"),
        mode=mode)


def _kinds(res, kind):
    return [e for e in res["events"] if e["kind"] == kind]


def _damage(res, player=None):
    out = [(e["player"], e["amount"]) for e in res["lp_changes"]
           if e["kind"] == "damage"]
    return [a for p, a in out if player is None or p == player]


def _diff_key(res):
    return {
        "status": res["status"],
        "win": ((res["win_event"]["player"], res["win_event"]["reason"])
                if res["win_event"] else None),
        "damage": [(e["player"], e["amount"])
                   for e in res["events"] if e["kind"] in ("damage", "recover")],
        "battles": [(e["attacker_atk"], e["target_atk"],
                     e["attacker_destroyed"], e["target_destroyed"])
                    for e in res["events"] if e["kind"] == "battle"],
        "attacks": [(e["attacker"]["player"], e["attacker"]["sequence"],
                     None if e["target"] is None
                     else (e["target"]["player"], e["target"]["sequence"]))
                    for e in res["events"] if e["kind"] == "attack"],
        "draws": [(e["player"], e["count"], e["codes"])
                  for e in res["events"] if e["kind"] == "draw"],
        "actions": [a["label"] for a in res["actions"]],
    }
