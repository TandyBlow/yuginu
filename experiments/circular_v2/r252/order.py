"""Order backward-derived steps and validate them with the abstract executor."""
import json

from . import executor as EX
from .world import World


def initial_world(cfg, hand_req):
    hand = list(cfg["fixed_hand"].elements()) if cfg["fixed_hand"] is not None \
        else list(hand_req.elements())
    return World(cfg["deck_full"], hand=hand, field=cfg["field_specs"],
                 grave=cfg["grave_specs"], szone=cfg["szone_specs"],
                 normal_used=cfg["normal_used"],
                 opp_field=cfg.get("opp_field") or ())


def _step_key(step):
    return json.dumps(step, sort_keys=True, ensure_ascii=False)


def order_steps(steps, world0, goal, max_nodes=30000):
    """Find a legal permutation of steps; each step is checked by forward run."""
    nodes = [0]
    errors = []
    seen = set()

    def dfs(world, remaining, path):
        if nodes[0] >= max_nodes:
            return None
        nodes[0] += 1
        if not remaining:
            ok, reason = EX.check_goal(world, goal)
            return (path, world, ok, reason)
        key = (tuple(sorted(_step_key(s) for s in remaining)), world.sig())
        if key in seen:
            return None
        seen.add(key)
        failed = set()
        for i, step in enumerate(remaining):
            sk = _step_key(step)
            if sk in failed:
                continue
            ns, err = EX.run_step(world, step)
            if ns is None:
                failed.add(sk)
                if len(errors) < 60:
                    errors.append({"step": step, "error": err})
                continue
            res = dfs(ns, remaining[:i] + remaining[i + 1:], path + [step])
            if res is not None and res[2]:
                return res
        return None

    res = dfs(world0, list(steps), [])
    if res is None:
        return {"ok": False, "steps": [], "world": None,
                "order_nodes": nodes[0], "truncated": nodes[0] >= max_nodes,
                "errors": errors}
    path, world, ok, reason = res
    return {"ok": bool(ok), "steps": path, "world": world,
            "order_nodes": nodes[0], "truncated": nodes[0] >= max_nodes,
            "goal_reason": reason, "errors": errors}
