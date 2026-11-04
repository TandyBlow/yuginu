"""Summon API records; Step and Complete are protocol phases, not summon counts."""
from .arguments import expression_slots, summary
from .capabilities import METHOD_FAMILIES

SUMMON_PHASE = {"SpecialSummon": "direct", "SpecialSummonStep": "step",
                "SpecialSummonComplete": "complete"}
SUMMON_FAMILY = {method: METHOD_FAMILIES[method][0] for method in SUMMON_PHASE}
SUMMON_FIELDS = ("target", "summon_type", "summoning_player", "recipient",
                 "nocheck", "nolimit", "position", "zone")


def complete_arity_violation(args):
    """Complete 协议契约 arity=0：带参调用不落记录（mapper 与分类镜像同一判据），
    site 记 unsupported 入 uncovered 缺口账，参数绝不静默丢弃。"""
    return bool(args)


def summon_record(method, args, span, context):
    card_id, path, function = context
    phase = SUMMON_PHASE[method]
    record = {"card_id": card_id, "path": path, "function": function, "span": span,
              "atom_type": SUMMON_FAMILY[method], "sub_type": "", "quantity": None,
              "summon_phase": phase, "successful_summons": None,
              "record_role": "protocol_event" if phase == "complete" else "action_candidate",
              "protocol_group": None,
              "protocol_status": "direct_api_call" if phase == "direct" else "unresolved",
              "protocol_reason": None if phase == "direct" else "not_associated"}
    if phase != "complete":
        record.update({field: summary(args[i] if i < len(args) else None)
                       for i, field in enumerate(SUMMON_FIELDS)})
        record["expr_args"] = expression_slots(
            args, tuple((field + "_expr", i) for i, field in enumerate(SUMMON_FIELDS)))
    return record
