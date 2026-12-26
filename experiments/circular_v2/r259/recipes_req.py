"""Tactic requirement parsing and core-set selection (split from recipes)."""
import hashlib
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r255 import compile_plan as CP

from . import composition_rel as CR


def _h(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def tactic_req(t):
    si = t.get("slots_info") or {}
    main = Counter({int(k): int(v) for k, v in
                    (si.get("required_main") or {}).items()})
    extra = Counter({int(k): int(v) for k, v in
                     (si.get("required_extra") or {}).items()})
    if not main and t.get("plan"):
        m, x = CP._required(t["plan"])
        main, extra = Counter(m), Counter(x)
    return main, extra


def tactic_hand(t):
    sl = t.get("slots") or {}
    out = set()
    for s in sl.get("H") or ():
        c = s.get("source_cid")
        if c is None and s.get("k") == "named":
            c = s.get("cid")
        if c is not None:
            out.add(int(c))
    return out


def tactic_core_ok(t, max_copies=3, extra_limit=15):
    main, extra = tactic_req(t)
    if any(n > max_copies for n in main.values()):
        return False, "copy_limit"
    if any(n > max_copies for n in extra.values()):
        return False, "extra_copy_limit"
    if sum(extra.values()) > extra_limit:
        return False, "extra_too_large"
    return True, None


def select_core(tactics, index, limit=6, max_copies=3, extra_limit=15,
                main_size=40, target=None, exclude_starters=(),
                require_single_theme=False):
    """Greedy legal tactic set: distinct starters, linked relations first."""
    cand = []
    for t in tactics:
        if t.get("starter") in exclude_starters:
            continue
        if target is not None:
            txt = str(t.get("plan")) + str(t.get("required_main")) + \
                str(t.get("extra_target"))
            if str(int(target)) not in txt:
                continue
        ok, _ = tactic_core_ok(t, max_copies, extra_limit)
        if not ok:
            continue
        if not (t.get("slots") or {}).get("H") and not t.get("extra_target"):
            continue
        cand.append(t)
    cand.sort(key=lambda t: (
        0 if str(t.get("evidence")) in ("S5", "S4") else 1,
        1 if (t.get("P") or {}).get("opponent_play_required") else 0,
        0 if (t.get("plan") or {}).get("external") else 1,
        len((t.get("slots") or {}).get("H") or ()),
        _h(index.name, "core", t.get("id"))))
    picked, starters = [], set()
    effs = {t["id"]: CR.tactic_effect(t, index=index) for t in cand}
    for t in cand:
        if len(picked) >= limit:
            break
        st = t.get("starter")
        if st in starters and len(picked) > 0:
            continue
        trial = picked + [t]
        main_union, extra_union = Counter(), Counter()
        for x in trial:
            m, e = tactic_req(x)
            for c, n in m.items():
                main_union[c] = max(main_union[c], n)
            for c, n in e.items():
                extra_union[c] = max(extra_union[c], n)
        if any(n > max_copies for n in list(main_union.values()) +
               list(extra_union.values())):
            continue
        if sum(main_union.values()) > main_size:
            continue
        if sum(extra_union.values()) > extra_limit:
            continue
        if require_single_theme and picked:
            sc_new = {s for c in tactic_hand(t) | set(tactic_req(t)[0])
                      for s in C.setcodes(c)}
            sc_old = {s for x in picked
                      for c in tactic_hand(x) | set(tactic_req(x)[0])
                      for s in C.setcodes(c)}
            if sc_new and sc_old and not (sc_new & sc_old):
                continue
        picked.append(t)
        starters.add(st)
    return picked
