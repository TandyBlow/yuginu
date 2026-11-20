"""Hand/deck transfer call candidates; subtype, source zone and success stay open."""
from .arguments import expression_slots, summary


def transfer_record(method, args, span, context, overlaps=()):
    """Retain actual target/recipient/sequence/reason parameters without defaults."""
    card_id, path, function = context
    deck = method == "SendtoDeck"
    fields = (("target_expr", 0), ("recipient_expr", 1),
              ("sequence_expr", 2), ("reason_expr", 3)) if deck else (
              ("target_expr", 0), ("recipient_expr", 1), ("reason_expr", 2))
    reason_idx = 3 if deck else 2
    record = {
        "card_id": card_id, "path": path, "function": function, "span": span,
        "atom_type": "SEND_TO_DECK" if deck else "SEND_TO_HAND",
        "sub_type": "", "quantity": None,
        "target": summary(args[0] if args else None),
        "recipient": summary(args[1] if len(args) > 1 else None),
        "reason": summary(args[reason_idx]) if len(args) > reason_idx else None,
        "expr_args": expression_slots(args, fields),
    }
    if deck:
        record["sequence"] = summary(args[2] if len(args) > 2 else None)
    else:
        record["overlaps_with"] = list(overlaps)  # other candidate rows at this site
    return record
