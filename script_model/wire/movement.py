"""SendtoGrave/Remove call candidates, without resolving target lineage or success."""
from .arguments import expression_slots, summary


def movement_record(method, args, span, context):
    """Retain target/position/reason expressions; no cost or destruction inference."""
    card_id, path, function = context
    banish = method == "Remove"
    slots = (("target_expr", 0), ("pos_expr", 1), ("reason_expr", 2)) \
        if banish else (("target_expr", 0), ("reason_expr", 1))
    reason_idx = 2 if banish else 1
    return {
        "card_id": card_id, "path": path, "function": function, "span": span,
        "atom_type": "BANISH" if banish else "SEND_TO_GY",
        "sub_type": "", "quantity": None,
        "target": summary(args[0] if args else None),
        "pos": summary(args[1]) if banish and len(args) > 1 else None,
        "reason": summary(args[reason_idx]) if len(args) > reason_idx else None,
        "expr_args": expression_slots(args, slots),
    }
