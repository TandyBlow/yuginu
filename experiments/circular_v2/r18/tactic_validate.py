"""Counterfactual rollout helpers for tactic validation."""
from ..r16.policy import policy_decline
from ..r16.search_core import _deterministic, _do
from . import info as I
from . import ordering as O


def _follow(runner, player, horizon):
    start_t, start_p = runner.state["turn_count"], runner.state["turn_player"]
    for _ in range(horizon):
        win = runner.win_info()
        if win:
            return "WIN" if win["winner"] == player else "LOSE"
        if runner.ev["kind"] != "prompt":
            return runner.ev["kind"]
        if (runner.state["turn_count"] != start_t or
                runner.state["turn_player"] != start_p):
            return "turn_changed"
        p = runner.prompt()
        legal, meta = runner.legal(p)
        if meta.get("blocked") or not legal:
            return "no_legal"
        snap = runner.snapshot2()
        obs = I.public_observation(snap, player)
        if p.get("player") != player:
            entry = _deterministic(runner, p, legal, policy_decline)
            if entry is None:
                return "opp_stuck"
            continue
        choice = O.order_choices(p, legal, obs, player, None)[0]
        _, retry = _do(runner, choice, p)
        if retry:
            return "retry"
    win = runner.win_info()
    if win:
        return "WIN" if win["winner"] == player else "LOSE"
    return "horizon"


def _counterfactual(runner, prompt, legal, chosen_label, player, horizon):
    alts = [c for c in legal if c["label"] != chosen_label][:2]
    cp = runner.save()
    out = []
    for alt in alts:
        runner.restore(cp)
        _, retry = _do(runner, alt, prompt)
        outcome = "retry" if retry else _follow(runner, player, horizon)
        out.append({"alternative": alt["label"], "outcome": outcome})
    runner.restore(cp)
    runner.pop(cp)
    return {"tested": len(out), "alternatives": out,
            "alternative_wins": sum(1 for x in out if x["outcome"] == "WIN")}


def _obs_summary(obs, player):
    if not obs:
        return {}
    z = obs["zones"][str(player)]
    return {"hand": [c.get("code") for c in z.get("hand", [])],
            "mzone": [(c.get("code"), c.get("sequence"))
                      for c in z.get("mzone", []) if c.get("code")],
            "lp": obs.get("lp"), "phase": obs.get("phase")}
