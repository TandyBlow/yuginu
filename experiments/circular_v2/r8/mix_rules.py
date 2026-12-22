"""Material validation for AddSynchroMixProcedure slot semantics."""
import itertools

from .filters import card_matches_filter


def _match(db, filt, target_db, seq):
    if not filt:
        return True
    if filt.get("any_of"):
        return any(_match(db, sub, target_db, seq)
                   for sub in filt["any_of"])
    return card_matches_filter(db, filt, actor_db=target_db, seq=seq)


def mix_combo_ok(proc, entries, facts, target_db):
    """entries: list of (seq, code) or (None, code)."""
    slot_filters = proc.get("mix_slot_filters")
    if slot_filters is None:
        slot_filters = [None]
    f4 = proc.get("mix_f4_filter")
    min_f4 = int(proc.get("mix_min_f4", proc.get("min_non_tuners") or 0))
    max_f4 = proc.get("mix_max_f4", proc.get("max_non_tuners"))
    n = len(entries)
    slots = len(slot_filters)
    if n < slots + min_f4:
        return False
    if max_f4 is not None and n > slots + int(max_f4):
        return False
    rest_n = n - slots

    def db_of(code):
        return (facts.get(int(code)) or {}).get("db")

    for perm in itertools.permutations(range(n), slots):
        ok = True
        for filt, idx in zip(slot_filters, perm):
            seq, code = entries[idx]
            if not _match(db_of(code), filt, target_db, seq):
                ok = False
                break
        if not ok:
            continue
        rest = [entries[i] for i in range(n) if i not in perm]
        if rest_n < min_f4:
            continue
        if rest_n and not all(_match(db_of(code), f4, target_db, seq)
                              for seq, code in rest):
            continue
        return True
    return False
