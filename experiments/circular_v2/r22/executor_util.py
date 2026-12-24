"""Helpers for executing plans on the real engine."""
from .. import attack_rules as AR
from . import card_meta as CM
from . import op_model as OM
from . import plan_state as PS
from . import resources as RS


DECLINE_LABELS = ("no_chain", "cancel", "no", "finish")


def _decline_choice(prompt, legal):
    for c in legal:
        lab = str(c.get("label", ""))
        if lab in ("no_chain", "cancel", "no") or lab.startswith("no:"):
            return c
    return None


def _flatten_ops(plan_or_ops):
    if isinstance(plan_or_ops, dict) and plan_or_ops.get("steps") is not None:
        out = []
        for si, step in enumerate(plan_or_ops["steps"]):
            for oi, op in enumerate(step.get("ops") or []):
                oc = dict(op)
                oc["_plan_step"] = si
                oc["_plan_op"] = oi
                out.append(oc)
        return out
    if isinstance(plan_or_ops, dict) and plan_or_ops.get("ops") is not None:
        return [dict(o) for o in plan_or_ops["ops"]]
    out = []
    for si, item in enumerate(plan_or_ops or []):
        if isinstance(item, dict) and item.get("ops") is not None:
            for oi, op in enumerate(item["ops"]):
                oc = dict(op)
                oc["_plan_step"] = si
                oc["_plan_op"] = oi
                out.append(oc)
        else:
            out.append(dict(item))
    return out


def _match_choice(op, prompt, legal):
    best = None
    for ci, ch in enumerate(legal):
        ok, spec = OM.op_matches(op, prompt, ch)
        if not ok:
            continue
        score = (spec, -ci)
        if best is None or score > best[0]:
            best = (score, ci)
    return None if best is None else best[1]


def _labels(legal, limit=30):
    return [str(c.get("label", ""))[:120] for c in legal[:limit]]


def _optimistic_battle_cap(snap, viewer, attack_profile):
    opp = 1 - viewer
    s = AR.attack_summary(snap, viewer)
    try:
        z = (snap.get("zones") or {}).get(str(viewer), {}).get("mzone", [])
    except Exception:
        z = []
    try:
        gz = (snap.get("zones") or {}).get(str(viewer), {}).get("grave", [])
    except Exception:
        gz = []
    grave_codes = [c.get("code") for c in gz if isinstance(c, dict)]
    prof = attack_profile or {}
    total, best = 0, 0
    for c in z:
        code = c.get("code")
        if code is None:
            continue
        feat = RS.feature(code)
        if feat.get("cannot_attack") or feat.get("cannot_direct_attack"):
            continue
        if not CM.type_flags(code).get("monster"):
            continue
        obs = prof.get(str(code)) or {}
        atk = PS.profile_battle_atk(code, obs, grave_codes)
        if atk > 0:
            total += atk
            best = max(best, atk)
    opt = max(best, 0) if s.get("player_announce") else total
    return max(int(s.get("cap") or 0), opt)


def _finish_battle_step(r, p, legal, viewer, attacked,
                        attack_profile=None):
    snap = r.snapshot2()
    opp = 1 - viewer
    opp_lp = int((snap.get("lp") or [0, 0])[opp])
    name = p.get("name")
    if opp_lp <= 0:
        return "win", legal[0]
    if name == "SELECT_IDLECMD":
        s = AR.attack_summary(snap, viewer)
        cap = _optimistic_battle_cap(snap, viewer, attack_profile)
        opp_mz = len((snap.get("zones") or {}).get(str(opp), {}).get(
            "mzone") or [])
        if opp_mz == 0 and cap >= opp_lp:
            for c in legal:
                if c.get("label") == "to_bp":
                    return "apply", c
        return "goal_unmet", None
    if name == "SELECT_BATTLECMD":
        attacks = [c for c in legal if str(c.get("label", "")).startswith(
            ("attack:", "direct_attack"))]
        if not attacks:
            return "goal_unmet", None
        return "attack", attacks[0]
    if name in ("SELECT_CHAIN", "SELECT_EFFECTYN", "SELECT_YESNO",
                "SELECT_OPTION"):
        ch = _decline_choice(p, legal) or _decline_choice(None, legal)
        return ("apply", ch) if ch is not None else ("stuck", None)
    return "stuck", None
