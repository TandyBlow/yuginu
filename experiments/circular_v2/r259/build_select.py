"""Core-tactic variant selection (split from build_core)."""
from . import handeval as HE, recipes as RC


def _core_cards(core):
    out = set()
    for t in core:
        m, x = RC.tactic_req(t)
        out |= set(m) | set(x)
    return out


def _select_variant(index, tactics, variant, max_copies, extra_limit,
                    main_size, target, seed):
    if variant == "alternate":
        prim = RC.select_core(tactics, index, limit=6, max_copies=3,
                              extra_limit=extra_limit, main_size=main_size,
                              target=target)
        excl = {t.get("starter") for t in prim}
        alt = RC.select_core(tactics, index, limit=6, max_copies=max_copies,
                             extra_limit=extra_limit, main_size=main_size,
                             target=target, exclude_starters=excl)
        if len(alt) < 2:
            ids = {t["id"] for t in prim}
            alt = RC.select_core([t for t in tactics if t["id"] not in ids],
                                 index, limit=6, max_copies=max_copies,
                                 extra_limit=extra_limit,
                                 main_size=main_size, target=target)
        return alt
    if variant == "utility":
        util = HE.utility_cards(index)
        pref, rest = [], []
        for t in tactics:
            m, _ = RC.tactic_req(t)
            if (set(m) | RC.tactic_hand(t)) & util:
                pref.append(t)
            else:
                rest.append(t)
        core = RC.select_core(pref, index, limit=3, max_copies=max_copies,
                              extra_limit=extra_limit, main_size=main_size,
                              target=target)
        core += RC.select_core(rest, index, limit=6 - len(core),
                               max_copies=max_copies,
                               extra_limit=extra_limit, main_size=main_size,
                               target=target,
                               exclude_starters={t.get("starter")
                                                 for t in core})
        return core
    return RC.select_core(tactics, index, limit=6, max_copies=max_copies,
                          extra_limit=extra_limit, main_size=main_size,
                          target=target,
                          require_single_theme=(variant == "single_theme"))
