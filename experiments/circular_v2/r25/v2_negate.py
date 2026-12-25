"""Classify negation (negate activation/effect) and field-effect erase."""
from . import model as M
from . import v2_support as S

_NEG = ("NegateActivation", "NegateEffect", "NegateSummon")
_ATTACHED = {"Destroy": "destroy", "Remove": "banish",
             "SendtoGrave": "send_grave", "SendtoHand": "to_hand",
             "SendtoDeck": "to_deck", "Control": "control_change"}


def _opponent_target(analysis):
    filt = S.filter_names(analysis)
    if any(x in filt for x in ("NegateAnyFilter", "NegateEffectMonsterFilter",
                               "NegateMonsterFilter", "NegateSpsummonFilter")):
        return True
    for c in analysis.get("calls") or ():
        if c.get("name") in ("SelectTarget", "SelectMatchingCard"):
            args = c.get("args") or []
            if len(args) >= 5 and "1-tp" not in str(args[2]) \
                    and "0" == str(args[3]) and "LOCATION_" in str(args[4]):
                return True
        if c.get("name") in ("IsExistingTarget", "IsExistingMatchingCard"):
            args = c.get("args") or []
            if len(args) >= 4 and "0" == str(args[2]) \
                    and "LOCATION_" in str(args[3]):
                return True
    return False


def _scope(direct):
    cs = S.consts(direct)
    filt = S.filter_names(direct)
    if "NegateAnyFilter" in filt or "NegateSpsummonFilter" in filt:
        return "omni"
    if "NegateEffectMonsterFilter" in filt or "NegateMonsterFilter" in filt:
        return "monster"
    has_m = "TYPE_MONSTER" in cs
    has_act = "EFFECT_TYPE_ACTIVATE" in cs
    has_s = "TYPE_SPELL" in cs or has_act
    has_t = "TYPE_TRAP" in cs or has_act
    if has_m and (has_s or has_t):
        return "omni"
    if has_s and has_t:
        return "spell_trap"
    if has_s:
        return "spell"
    if has_t:
        return "trap"
    if has_m:
        return "monster"
    return "omni"


def _hardness(direct):
    op = (direct.get("handlers") or {}).get("operation") or {}
    calls = {c.get("name") for c in (op.get("calls") or ())}
    attached = []
    for name, label in _ATTACHED.items():
        if name in calls:
            attached.append(label)
    hard = "hard" if any(x in attached for x in ("destroy", "banish")) \
        else "soft"
    return hard, attached


def _state(record, generated):
    if generated:
        return "needs_setup"
    kind = record.get("kind") or ""
    events = record.get("event_codes") or ()
    if kind in ("continuous", "field", "single"):
        return "needs_setup"
    if kind == "quick":
        return "conditional_on_event" if any("CHAINING" in e for e in events) \
            else "activatable_now"
    if kind.startswith("trigger"):
        return "needs_setup"
    if kind in ("activate", "ignition"):
        return "needs_setup"
    return "abstract"


def _negate_cap(card_id, meta, record, direct, generated=False, parent=""):
    modes = [n for n in _NEG if S.has_call(direct, n)]
    if not modes:
        return []
    mode_map = {"NegateActivation": "activate", "NegateEffect": "effect",
                "NegateSummon": "summon"}
    mode = mode_map[modes[0]]
    hard, attached = _hardness(direct)
    scope = _scope(direct)
    tgt = S.target_fields(direct, default_side="opponent")
    eid = ("granted:" if generated else "") + record.get("effect_id", "")
    group = "%d:%s" % (card_id, eid)
    conds = S.conditions_list(record, direct)
    costs = S.costs_list(record, direct)
    uses = S.uses_label(record)
    if uses == "unlimited" and "remove_counter" in costs:
        uses = "counter_limited"
    cap = M.Capability(
        kind="negate", card_id=card_id, card_name=meta.get("name", ""),
        effect_id=eid, source="v2_ast", evidence="V0_v2_ast",
        state=_state(record, generated),
        subtypes=("negate_" + mode, "scope_" + scope, "hardness_" + hard),
        conditions=conds, response_events=S.response_events(record),
        timing=S.timing_label(record), costs=costs,
        resource_costs=list(costs),
        resolution=["negate_%s" % mode] + attached,
        target_zone="chain", target_scope="single", target_count=1,
        duration=S.duration_label(record, direct), uses=uses,
        negate_mode=mode, negate_scope=scope, hardness=hard,
        attached_processing=attached, activation_group=group,
        branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
        generated_from=parent,
        raw_handler=",".join((record.get("handlers") or {}).values()),
        multi_card=False,
        extra={"consts": [c for c in S.consts(direct)
                          if c.startswith(("TYPE_", "PHASE_"))],
               "filter": S.filter_names(direct)[:200]})
    return [cap]


def classify_negate(card_id, meta, record, direct, generated=False,
                    parent="", parent_has_erase=False):
    if generated:
        if record.get("clone_of") or parent_has_erase:
            return []
        return _negate_cap(card_id, meta, record, direct, True, parent)
    return _negate_cap(card_id, meta, record, direct)


def has_erase(direct):
    cs = S.consts(direct)
    if S.has_call(direct, "NegateRelatedChain"):
        return True
    return any(x in cs for x in ("EFFECT_DISABLE", "EFFECT_DISABLE_EFFECT",
                                 "EFFECT_DISABLE_TRAPMONSTER"))


def classify_erase(card_id, meta, record, direct, parent_has_erase=False,
                   generated=False, parent=""):
    if not has_erase(direct):
        return []
    if not _opponent_target(direct):
        return []
    if generated and parent_has_erase:
        return []
    cs = S.consts(direct)
    tgt = S.target_fields(direct, default_side="opponent")
    tags = []
    if "EFFECT_DISABLE_EFFECT" in cs:
        tags.append("effect_disable")
    if "EFFECT_DISABLE" in cs:
        tags.append("disable")
    if "EFFECT_DISABLE_TRAPMONSTER" in cs:
        tags.append("trap_monster_disable")
    if "NegateRelatedChain" in S.call_names(direct):
        tags.append("negate_related_chain")
    if record.get("kind") == "activate" and "TYPE_SPELL" in cs \
            and "TYPE_TRAP" in cs:
        tags.append("lingering_column")
    eid = ("generated:" if generated else "") + record.get("effect_id", "")
    cap = M.Capability(
        kind="erase", card_id=card_id, card_name=meta.get("name", ""),
        effect_id=eid, source="v2_ast", evidence="V0_v2_ast",
        state=_state(record, generated),
        subtypes=tuple(tags) or ("field_effect_negate",),
        conditions=S.conditions_list(record, direct),
        response_events=S.response_events(record),
        timing=S.timing_label(record), costs=S.costs_list(record, direct),
        resolution=["negate_field_effect"] + tags,
        target_zone=S.erase_zone(direct), target_scope=tgt["target_scope"],
        target_count=tgt["target_count"], duration=S.duration_label(record, direct),
        uses=S.uses_label(record), negate_mode="effect",
        negate_scope="opponent_field", hardness="lingering",
        activation_group="%d:%s:erase" % (card_id, eid),
        branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
        generated_from=parent, tags=tags, multi_card=False,
        raw_handler=",".join((record.get("handlers") or {}).values()),
        extra={"consts": [c for c in cs if c.startswith(("TYPE_", "PHASE_"))],
               "filter": S.filter_names(direct)[:200]})
    return [cap]
