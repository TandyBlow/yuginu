"""Field availability ledger; expression retention is separate from resolved values."""
from .summon import SUMMON_FIELDS


def field_counts(atoms):
    stats = {}

    def bump(family, field, known):
        slot = stats.setdefault(family, {}).setdefault(
            field, {"known": 0, "unknown": 0})
        slot["known" if known else "unknown"] += 1

    for atom in atoms:
        family = atom["atom_type"]
        if family == "LP_RECOVER":
            bump(family, "amount", atom.get("amount") is not None)
            bump(family, "player_arg", atom.get("player_arg") is not None)
        elif family == "DESTROY":
            bump(family, "target", atom.get("target") is not None)
        elif family == "SEARCH":
            bump(family, "source_locations", bool(atom.get("source_locations")))
            link = atom.get("linkage")
            stats.setdefault(family, {}).setdefault(
                "linkage", {"confirmed": 0, "unresolved": 0})[link] += 1
        elif family in ("DRAW", "LP_DAMAGE"):
            for field in ("amount", "amount_src", "player_arg", "reason",
                          "player_expr", "amount_expr", "reason_expr"):
                bump(family, field, atom.get(field) is not None)
        elif family in ("SEND_TO_GY", "BANISH"):
            for field in ("target", "reason", "target_expr", "reason_expr"):
                bump(family, field, atom.get(field) is not None)
            if family == "BANISH":
                for field in ("pos", "pos_expr"):
                    bump(family, field, atom.get(field) is not None)
        elif family in ("SEND_TO_HAND", "SEND_TO_DECK"):
            for field in ("target", "recipient", "reason", "target_expr",
                          "recipient_expr", "reason_expr"):
                bump(family, field, atom.get(field) is not None)
            if family == "SEND_TO_DECK":
                for field in ("sequence", "sequence_expr"):
                    bump(family, field, atom.get(field) is not None)
        elif atom.get("summon_phase"):
            if atom["summon_phase"] != "complete":
                for field in SUMMON_FIELDS:
                    bump(family, field, atom.get(field) is not None)
                    bump(family, field + "_expr", atom.get(field + "_expr") is not None)
            status = atom["protocol_status"]
            statuses = stats.setdefault(family, {}).setdefault("protocol_status", {})
            statuses[status] = statuses.get(status, 0) + 1
        bump(family, "quantity", atom.get("quantity") is not None)
        bump(family, "effects", bool(atom.get("effects")))
    return stats
