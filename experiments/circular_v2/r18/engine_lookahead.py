"""Snapshot, scoring, signature, auto-apply, and lookahead helpers."""
from ..replay import prompt_hash
from ..r16.policy import policy_decline
from ..r16.search_core import _do, _deterministic
from ..r16.lethal_order import order_choices as r16_order
from . import heuristic as H
from . import info as I
from . import macro as M
from . import ordering as O
from . import v2_features as VF


def _score(ctx, obs, depth):
    if ctx.use_v2:
        return H.score_state(obs, ctx.player, ctx, depth)
    return H.score_baseline(obs, ctx.player, depth)


def _obs(ctx, runner):
    snap = runner.snapshot2()
    return (I.public_observation(snap, ctx.player)
            if ctx.information_mode == "public_info" else snap)


def _sig(ctx, p, obs):
    pkey = (I.public_prompt_key(p, ctx.player)
            if ctx.information_mode == "public_info" else prompt_hash(p))
    okey = I.state_key(obs, ctx.information_mode, ctx.player)
    return (p["name"], pkey, okey), okey


def _apply_auto(ctx, runner, p, legal, prefix, depth):
    is_attacker = (p.get("player") == ctx.player)
    if is_attacker and len(legal) == 1:
        entry, retry = _do(runner, legal[0], p)
        return entry, retry
    if not is_attacker and ctx.opponent_mode_policy():
        entry = _deterministic(runner, p, legal, policy_decline)
        return entry, entry is None
    return None, True


def _lookahead(ctx, runner, depth):
    """Score a child by rolling ordering forward a few meaningful choices."""
    if ctx.lookahead_steps < 0:
        return None, False
    lcp = runner.save()
    win_seen = False
    start_t = runner.state["turn_count"]
    start_p = runner.state["turn_player"]
    try:
        decisions = 0
        guard = 0
        while guard < 120:
            guard += 1
            win = runner.win_info()
            if win is not None:
                if win["winner"] != ctx.player:
                    return None, False
                win_seen = True
                break
            if runner.ev["kind"] == "end":
                return None, False
            if (runner.state["turn_count"] != start_t or
                    runner.state["turn_player"] != start_p):
                return None, False
            if runner.ev["kind"] != "prompt":
                break
            p = runner.prompt()
            legal, meta = runner.legal(p)
            if meta.get("blocked") or not legal:
                return None, False
            if p.get("player") != ctx.player:
                if _deterministic(runner, p, legal, policy_decline) is None:
                    return None, False
                continue
            if len(legal) == 1:
                _, retry = _do(runner, legal[0], p)
                if retry:
                    return None, False
                continue
            tactical = p.get("name") not in M.MEANINGFUL
            if not tactical and decisions >= ctx.lookahead_steps:
                break
            if not tactical:
                decisions += 1
            obs = _obs(ctx, runner)
            if ctx.ordering == "r16":
                choice = r16_order(p, legal, obs, ctx.player, None)[0]
            else:
                choice = O.order_choices(p, legal, obs, ctx.player, ctx)[0]
            _, retry = _do(runner, choice, p)
            if retry:
                return None, False
        if runner.win_info() is not None and runner.win_info()["winner"] == ctx.player:
            win_seen = True
        obs = _obs(ctx, runner)
        score = _score(ctx, obs, depth)
        if win_seen:
            score = dict(score)
            score["utility"] = round(score["utility"] + 1e6, 2)
            score["lookahead_win"] = True
        return score, win_seen
    except Exception as exc:
        ctx.lookahead_error = f"{type(exc).__name__}: {exc}"
        return None, False
    finally:
        runner.restore(lcp)
        runner.pop(lcp)


def _child_record(ctx, runner, p, c, idx, working, depth, path, first,
                  plan_bonus, plan_why):
    entry, retry = _do(runner, c, p)
    if retry:
        ctx.note_leaf("retry", first, p["name"])
        return None
    lab = c["label"]
    ctx.by_action[lab.split(":", 1)[0]] += 1
    for cc in (c.get("cards") or []):
        if cc.get("code"):
            ctx.by_action_card[VF.card_label(cc["code"])] += 1
    child_prefix = working + [entry]
    cwin = runner.win_info()
    if cwin:
        kind = "win" if cwin["winner"] == ctx.player else "win_other"
        ctx.note_leaf(kind, first, p["name"])
        if kind == "win":
            return {"win": True, "route": child_prefix}
        return None
    if runner.ev["kind"] == "end":
        ctx.note_leaf("engine_end", first, p["name"])
        return None
    if (ctx.start_turn is not None and
            (runner.state["turn_count"] != ctx.start_turn or
             runner.state["turn_player"] != ctx.start_player)):
        ctx.note_leaf("turn_changed", first, p["name"])
        return None
    csnap = runner.snapshot2()
    cobs = (I.public_observation(csnap, ctx.player)
            if ctx.information_mode == "public_info" else csnap)
    lscore, _ = _lookahead(ctx, runner, depth + 1)
    score = lscore if lscore is not None else _score(ctx, cobs, depth + 1)
    if plan_bonus is not None:
        score = dict(score)
        score["plan_bonus"] = plan_bonus[idx]
        score["plan_why"] = plan_why[idx]
        score["utility"] = round(score["utility"] + plan_bonus[idx], 2)
    ckey = I.state_key(cobs, ctx.information_mode, ctx.player)
    return {
        "prefix": child_prefix, "depth": depth + 1,
        "entry": entry, "label": lab, "choice": c,
        "obs_key": ckey, "score": score,
        "path": frozenset(path),
        "first": first if first is not None else lab,
        "prompt": p["name"],
        "step_plan": plan_why[idx] if plan_why else "",
    }
