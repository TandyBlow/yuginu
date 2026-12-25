"""Strict impedance accounting from capabilities."""
from . import model as M


def _group_key(c):
    if c.activation_group:
        return c.activation_group
    return "%s:%s:%s" % (c.card_id, c.effect_id, c.kind)


def _target_cards(c):
    if isinstance(c.target_count, int):
        return c.target_count
    if c.target_count in ("all", "all_opponent", None):
        return None
    try:
        return int(c.target_count)
    except (TypeError, ValueError):
        return None


def count_terminal(caps, realized_ids=None):
    """Count impedance units, separate hand discard/locks/protection.

    One activation group counts once even when it has multiple targets or
    attached processing (e.g. negate + destroy + discard). Multiple cards
    affected by one effect are recorded in ``potential_cards``, not units.
    """
    realized_ids = set(realized_ids or ())
    units, seen = [], set()
    extra_discard = []
    for c in caps:
        if not c.counted:
            continue
        if M.is_impedance(c):
            if realized_ids and c.effect_id not in realized_ids:
                continue
            key = _group_key(c)
            if key in seen:
                continue
            seen.add(key)
            units.append(c)
        elif c.kind == "discard":
            extra_discard.append(c)
    neg = [c for c in units if c.kind == "negate"]
    rem = [c for c in units if c.kind == "removal"]
    erase = [c for c in units if c.kind == "erase"]
    gb = [c for c in units if c.kind == "grave_banish"]
    potential = [_target_cards(c) for c in rem]
    known_potential = sum(x for x in potential if x is not None)
    field_wipe = any(c.target_scope == "all" or c.target_count == "all"
                     for c in rem)
    discards = extra_discard + [c for c in units
                                if "discard" in (c.tags or ())]
    discard_cards = sum(_target_cards(c) or 0 for c in discards)
    discard_any = any(c.target_scope == "random" or "random" in c.tags
                      for c in discards)
    locks = [c for c in caps if c.kind == "lock"]
    protections = [c for c in caps if c.kind == "protection"]
    recovery = [c for c in caps if c.kind == "recovery"]
    wins = [c for c in caps if c.kind == "direct_win"]
    burn = [c for c in caps if c.kind == "burn"]
    out = {
        "impedance_units": len(units),
        "negate_units": len(neg),
        "removal_units": len(rem),
        "erase_units": len(erase),
        "grave_banish_units": len(gb),
        "hard_negate_units": sum(1 for c in neg if c.hardness == "hard"),
        "soft_negate_units": sum(1 for c in neg if c.hardness == "soft"),
        "activation_negate_units": sum(
            1 for c in neg if c.negate_mode == "activate"),
        "effect_negate_units": sum(
            1 for c in neg if c.negate_mode == "effect"),
        "summon_negate_units": sum(
            1 for c in neg if c.negate_mode == "summon"),
        "omni_negate_units": sum(
            1 for c in neg if c.negate_scope == "omni"),
        "removal_potential_cards_known": known_potential,
        "removal_potential_unknown_units": sum(1 for x in potential
                                               if x is None),
        "field_wipe_units": sum(1 for c in rem if c in rem and (
            c.target_scope == "all" or c.target_count == "all")),
        "has_field_wipe": field_wipe,
        "discard_effect_units": len(discards),
        "discard_cards_known": discard_cards,
        "discard_random_any": discard_any,
        "lock_units": len(locks),
        "protection_units": len(protections),
        "recovery_units": len(recovery),
        "direct_win_units": len(wins),
        "burn_units": len(burn),
        "units": [u.to_dict() for u in units],
        "discard_effects": [u.to_dict() for u in discards],
        "locks": [u.to_dict() for u in locks],
        "protections": [u.to_dict() for u in protections],
        "recovery": [u.to_dict() for u in recovery],
        "direct_wins": [u.to_dict() for u in wins],
    }
    return out


def compare_vectors(a, b):
    """Partial order: dominated only if all dimensions >= and one >."""
    keys = ("impedance", "negate", "removal", "erase", "grave_banish",
            "discard", "locks", "protections", "recovery", "direct_wins")
    ge = all(a.get(k, 0) >= b.get(k, 0) for k in keys)
    gt = any(a.get(k, 0) > b.get(k, 0) for k in keys)
    if ge and gt:
        return "dominates"
    if all(a.get(k, 0) == b.get(k, 0) for k in keys):
        return "equal"
    if all(b.get(k, 0) >= a.get(k, 0) for k in keys):
        return "dominated_by"
    return "incomparable"
