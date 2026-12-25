"""Classify protection and lock capabilities."""
from . import model as M
from . import v2_support as S

_PROT = {
    "EFFECT_IMMUNE_EFFECT": "immune_effect",
    "EFFECT_CANNOT_BE_EFFECT_TARGET": "target",
    "EFFECT_CANNOT_BE_BATTLE_TARGET": "battle_target",
    "EFFECT_CANNOT_SELECT_BATTLE_TARGET": "battle_target",
    "EFFECT_INDESTRUCTABLE_BATTLE": "indestructible_battle",
    "EFFECT_INDESTRUCTABLE_EFFECT": "indestructible_effect",
    "EFFECT_DESTROY_REPLACE": "destroy_replacement",
    "EFFECT_LEAVE_FIELD_REDIRECT": "leave_replacement",
    "EFFECT_CANNOT_DISABLE": "cannot_disable",
}
_LOCK = {
    "EFFECT_CANNOT_SPECIAL_SUMMON": "special_summon",
    "EFFECT_CANNOT_SUMMON": "normal_summon",
    "EFFECT_CANNOT_ACTIVATE": "activate",
    "EFFECT_CANNOT_TRIGGER": "trigger",
    "EFFECT_CANNOT_ATTACK": "attack",
    "EFFECT_CANNOT_BE_FUSION_MATERIAL": "fusion_material",
    "EFFECT_CANNOT_BE_SYNCHRO_MATERIAL": "synchro_material",
    "EFFECT_CANNOT_BE_XYZ_MATERIAL": "xyz_material",
    "EFFECT_CANNOT_BE_LINK_MATERIAL": "link_material",
}


def _state(record):
    kind = record.get("kind") or ""
    if kind in ("continuous", "field", "single"):
        return "needs_setup"
    if kind == "quick":
        ev = record.get("event_codes") or ()
        return "conditional_on_event" if any("CHAINING" in e for e in ev) \
            else "activatable_now"
    if kind in ("activate", "ignition"):
        return "needs_setup" if kind == "activate" else "activatable_now"
    return "needs_setup"


def _codes(record, direct):
    codes = list(record.get("special_codes") or ())
    for c in sorted(S.consts(direct)):
        if c in _PROT or c in _LOCK:
            codes.append(c)
    seen, out = set(), []
    for c in codes:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def _target_range(direct):
    for c in direct.get("calls") or ():
        if c.get("name") == "SetTargetRange":
            return list(c.get("args") or ())
    return []


def classify_protection(card_id, meta, record, direct, generated=False):
    codes = [c for c in _codes(record, direct) if c in _PROT]
    if not codes:
        return []
    scopes = []
    for c in codes:
        if _PROT[c] not in scopes:
            scopes.append(_PROT[c])
    gid = record.get("effect_id", "")
    eid = ("generated:" if generated else "") + gid
    cap = M.Capability(
        kind="protection", card_id=card_id, card_name=meta.get("name", ""),
        effect_id=eid, source="v2_ast", evidence="V0_v2_ast",
        state=_state(record), subtypes=tuple(scopes),
        conditions=S.conditions_list(record, direct),
        response_events=S.response_events(record),
        timing=S.timing_label(record), costs=[],
        resolution=["protect_" + s for s in scopes], target_zone="self",
        target_scope="self", target_count=1,
        duration=S.duration_label(record, direct), uses=S.uses_label(record),
        activation_group="%d:%s:protection" % (card_id, eid),
        branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
        generated_from=record.get("clone_of") or "",
        raw_handler=",".join((record.get("handlers") or {}).values()),
        tags=["protection"], extra={"codes": codes,
                                   "target_range": _target_range(direct)})
    return [cap]


def classify_lock(card_id, meta, record, direct, generated=False):
    codes = [c for c in _codes(record, direct) if c in _LOCK]
    if not codes:
        return []
    scopes = []
    for c in codes:
        if _LOCK[c] not in scopes:
            scopes.append(_LOCK[c])
    gid = record.get("effect_id", "")
    eid = ("generated:" if generated else "") + gid
    tr = _target_range(direct)
    target_player = "self"
    if tr == ["0", "1"]:
        target_player = "opponent"
    elif tr == ["1", "1"]:
        target_player = "both"
    cap = M.Capability(
        kind="lock", card_id=card_id, card_name=meta.get("name", ""),
        effect_id=eid, source="v2_ast", evidence="V0_v2_ast",
        state=_state(record), subtypes=tuple(scopes),
        conditions=S.conditions_list(record, direct),
        response_events=S.response_events(record),
        timing=S.timing_label(record), costs=[],
        resolution=["lock_" + s for s in scopes], target_zone="player",
        target_scope="player", target_count=1,
        duration=S.duration_label(record, direct), uses=S.uses_label(record),
        activation_group="%d:%s:lock" % (card_id, eid),
        branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
        generated_from=record.get("clone_of") or "",
        raw_handler=",".join((record.get("handlers") or {}).values()),
        tags=["lock", target_player],
        extra={"codes": codes, "target_range": tr,
               "target_player": target_player})
    return [cap]
