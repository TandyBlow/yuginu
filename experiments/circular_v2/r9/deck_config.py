"""Deck variable pool derived from archetype metadata, not original ratios."""
from collections import Counter

from ..r8 import core
from ..r6.core import load_r6_deck

ARCH_SETCODES = (0x1d8, 0x1ce)
EXPLICIT_VARIABLE = (97556336,)  # listed as a starter; no setcode in CDB
MAX_COPIES = 3
DECK_SIZE = 40


def setcode_values(sc):
    return [int((int(sc) >> (16 * i)) & 0xFFFF) for i in range(4)]


def has_archetype(sc):
    vals = set(setcode_values(sc))
    return any(x in vals for x in ARCH_SETCODES)


def partition(deck_name=core.ELF_CAND):
    cards = core.load_cards()
    deck = load_r6_deck(deck_name)
    counts = Counter(int(x) for x in deck["main"])
    variable, fixed = [], []
    for code, n in sorted(counts.items()):
        meta = cards.get(code) or {}
        if has_archetype(meta.get("setcode", 0)) or code in EXPLICIT_VARIABLE:
            variable.append(code)
        else:
            fixed.append(code)
    return {
        "deck_name": deck_name,
        "variable_codes": variable,
        "fixed_codes": fixed,
        "fixed_counts": {c: int(counts[c]) for c in fixed},
        "extra": [int(x) for x in deck["extra"]],
        "original_variable_counts": {c: int(counts[c]) for c in variable},
    }


def variable_target_sum(part):
    return DECK_SIZE - sum(part["fixed_counts"].values())


def validate_counts(part, var_counts, fixed_extra_counts=None):
    vc = {int(k): int(v) for k, v in dict(var_counts).items()}
    if set(vc) - set(part["variable_codes"]):
        raise ValueError("unknown variable cards")
    if any(v < 0 or v > MAX_COPIES for v in vc.values()):
        raise ValueError("variable copy out of range")
    fixed = Counter(part["fixed_counts"])
    if fixed_extra_counts:
        fixed.update({int(k): int(v) for k, v in fixed_extra_counts.items()})
    total = sum(fixed.values()) + sum(vc.values())
    if total != DECK_SIZE:
        raise ValueError(f"deck size {total} != {DECK_SIZE}")
    return fixed


def deck_counts(part, var_counts, fixed_extra_counts=None):
    out = Counter(validate_counts(part, var_counts, fixed_extra_counts))
    out.update({int(k): int(v) for k, v in dict(var_counts).items()})
    return {int(k): int(v) for k, v in sorted(out.items()) if int(v) > 0}


def enumerate_variable_counts(codes, total, max_copies=MAX_COPIES):
    codes = sorted(int(c) for c in codes)

    def rec(i, left, acc):
        if i == len(codes):
            if left == 0:
                yield dict(acc)
            return
        c = codes[i]
        for n in range(min(max_copies, left) + 1):
            if n:
                acc[c] = n
            yield from rec(i + 1, left - n, acc)
            if n:
                del acc[c]

    yield from rec(0, int(total), {})


def subset_config(part):
    """8-card exhaustive subset; excluded 3 archetype cards fixed at 2 each."""
    excluded = [c for c in part["variable_codes"]
                if c in (97556336, 70488851, 25661743)]
    sub_vars = [c for c in part["variable_codes"] if c not in excluded]
    fixed_extra = {c: 2 for c in excluded}
    total = variable_target_sum(part) - sum(fixed_extra.values())
    return {"variable_codes": sub_vars, "excluded_fixed": fixed_extra,
            "variable_sum": total, "fixed_total":
            sum(part["fixed_counts"].values()) + len(excluded)}


def ydk_text(main_counts, extra_codes, side=()):
    lines = ["#main"]
    for c, n in sorted(main_counts.items()):
        lines.extend([str(int(c))] * int(n))
    lines.append("#extra")
    lines.extend(str(int(c)) for c in extra_codes)
    lines.append("!side")
    lines.extend(str(int(c)) for c in side)
    return "\n".join(lines) + "\n"


def write_ydk(path, main_counts, extra_codes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ydk_text(main_counts, extra_codes), encoding="utf-8")
    return path
