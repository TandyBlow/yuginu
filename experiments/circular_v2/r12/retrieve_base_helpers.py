"""Goal normalization, base game-rule satisfaction and resource metrics."""
import json

from . import v2_filters as F

ROLE_FLIP = {"self": "opponent", "opponent": "self"}
OPPOSITE = ROLE_FLIP
_STRIP = {"span", "rule", "role", "inherited_from", "call", "min_count",
          "count_check", "skipped", "goals", "source", "actor_checks",
          "event_actor_checks", "via_custom", "raw_event"}


def abs_role(role, side):
    if role in (None, "any", "unknown"):
        return "any"
    if role in ("self", "opponent"):
        return role if side == "self" else ROLE_FLIP[role]
    return role


def _clean(obj):
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()
                if k not in _STRIP and v not in (None, [], {}, False)}
    if isinstance(obj, list):
        out = [_clean(x) for x in obj]
        return [x for x in out if x not in (None, [], {}, False)]
    return obj


def goal_key(goal):
    k = goal.get("kind")
    if k == "exists_card":
        f = goal.get("filter") or {}
        return "exists:%s:%s:%s:%s" % (
            goal.get("owner"), ",".join(sorted(goal.get("locations") or ())),
            json.dumps(_clean(f), sort_keys=True, ensure_ascii=False),
            bool(goal.get("negated")))
    if k == "self_location":
        return "loc:%s" % ",".join(sorted(goal.get("locations") or ()))
    if k == "event":
        return "event:%s:%s" % (goal.get("event"), goal.get("actor"))
    if k == "event_any":
        return "event_any:%s:%s" % ("|".join(sorted(
            goal.get("events") or ())), goal.get("actor"))
    return k + ":" + json.dumps(_clean(goal), sort_keys=True, ensure_ascii=False)


def goal_brief(goal):
    k = goal.get("kind")
    out = {"kind": k}
    if k in ("event", "event_any"):
        out["event"] = goal.get("event") or goal.get("events")
        out["actor"] = goal.get("actor")
    elif k == "exists_card":
        out.update({"owner": goal.get("owner"),
                    "locations": goal.get("locations"),
                    "filter": F.describe_filter(goal.get("filter") or {}),
                    "negated": bool(goal.get("negated"))})
    elif k == "self_location":
        out["locations"] = goal.get("locations")
    elif k == "trap_ready":
        out["needs_prior_turn"] = goal.get("needs_prior_turn")
    elif k == "cost":
        out["cost"] = goal.get("cost")
        out["target"] = [_brief_constraint(t) for t in
                         (goal.get("target") or [])][:5]
    elif k == "self_card":
        out["owner"] = goal.get("owner")
    return out


def _brief_constraint(c):
    if not isinstance(c, dict):
        return {}
    return {"owner": c.get("owner"), "locations": c.get("locations"),
            "filter": F.describe_filter(c.get("filter") or {})}


def empty_metrics():
    return {
        "hand_cards": [], "normal_summons": 0, "special_summons": 0,
        "tributes": 0, "turns": 1, "extra_normal_summons": 0,
        "opponent_action": False, "opponent_choice": False,
        "opponent_deck_dep": False, "opponent_specific_resource": False,
        "opponent_any_resource": False, "own_initiated": True,
        "requires_opponent_field": False,
        "assumptions": [], "notes": [], "unresolved": [],
        "conflicts": [],
    }


def merge_metrics(*ms):
    out = empty_metrics()
    for m in ms:
        if not m:
            continue
        out["hand_cards"] = sorted(set(out["hand_cards"]) |
                                   set(m.get("hand_cards") or ()),
                                   key=str)
        for k in ("normal_summons", "special_summons", "tributes",
                  "extra_normal_summons"):
            out[k] += int(m.get(k) or 0)
        out["turns"] = max(out["turns"], int(m.get("turns") or 1))
        for k in ("opponent_action", "opponent_choice", "opponent_deck_dep",
                  "opponent_specific_resource", "opponent_any_resource",
                  "requires_opponent_field"):
            out[k] = out[k] or bool(m.get(k))
        out["own_initiated"] = out["own_initiated"] and \
            bool(m.get("own_initiated", True))
        for k in ("assumptions", "notes", "unresolved", "conflicts"):
            for x in m.get(k) or ():
                if x not in out[k]:
                    out[k].append(x)
    return out


def _m(assumption=None, notes=None, unresolved=None, **kw):
    m = empty_metrics()
    if assumption:
        m["assumptions"].append(assumption)
    for k in ("notes", "unresolved", "conflicts"):
        for x in (notes if k == "notes" else
                  unresolved if k == "unresolved" else kw.pop(k, None)) or ():
            m[k].append(x)
    for k, v in kw.items():
        if k in m:
            if k == "hand_cards":
                m[k] = sorted(set(m[k]) | set(v or ()), key=str)
            elif k == "turns":
                m[k] = max(int(m[k]), int(v or 1))
            else:
                m[k] = v if not isinstance(m.get(k), (int, float)) or \
                    isinstance(v, bool) else m[k] + v
    return m


def _is(meta, bit):
    return bool(int(meta.get("type", 0)) & bit)


def is_monster(meta):
    return _is(meta, 0x1)


def is_spell(meta):
    return _is(meta, 0x2)


def is_trap(meta):
    return _is(meta, 0x4)


def is_extra(meta):
    return is_monster(meta) and _is(meta, 0x40 | 0x2000 | 0x800000 | 0x4000000)


def decode_level(meta):
    raw = int(meta.get("level_raw", 0))
    return raw & 0xFF if _is(meta, 0x1000000) else raw


def tribute_need(meta):
    if not is_monster(meta) or is_extra(meta):
        return 0
    lv = decode_level(meta)
    return 0 if lv <= 4 else 1 if lv <= 6 else 2


_BATTLE_EVENTS = {
    "EVENT_ATTACK_ANNOUNCE", "EVENT_BATTLE_START", "EVENT_BATTLE_DAMAGE",
    "EVENT_DAMAGE_STEP_END", "EVENT_PRE_DAMAGE_CALCULATE", "EVENT_BATTLED",
    "EVENT_BATTLE_DESTROYING", "EVENT_BATTLE_DESTROYED",
    "EVENT_ATTACK_DISABLED", "EVENT_BE_BATTLE_TARGET",
    "EVENT_DAMAGE_CALCULATING", "EVENT_PRE_BATTLE_DAMAGE",
}
_BASE_PREDICATE_KINDS = {
    "phase", "turn_player", "lp_check", "numeric_check", "chain_check",
    "chain_info", "location_count", "check_location", "turn_count",
    "environment", "player_affected", "check_event", "chain_length",
    "event_reason", "event_actor", "reason_types", "reason_active_types",
    "reason_categories", "reason_codes", "reason_setcards", "reason_flags",
}
