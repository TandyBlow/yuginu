"""Extra-deck material matching over actual board instances."""
from itertools import combinations

from . import materials as MAT


def _part_ok(inst, part):
    if "normal_summoned" in (part.get("patterns") or []):
        if inst.get("prov") != "normal_summoned":
            return False
    return MAT.part_matches(inst["ident"], part)


def _assign(cards, parts):
    """True if cards can be partitioned among material parts."""
    if not parts:
        return False
    counts = [max(1, int(p.get("count") or 1)) for p in parts]
    at_least = [bool(p.get("at_least")) for p in parts]
    min_total = sum(counts)

    def dfs(pi, used, acc):
        if pi == len(parts):
            return len(used) == len(cards) and all(acc)
        need = counts[pi]
        part = parts[pi]
        cand = [i for i in range(len(cards)) if i not in used
                and _part_ok(cards[i], part)]
        if at_least[pi]:
            rest_need = sum(counts[pi + 1:])
            max_take = len(cards) - len(used) - rest_need
            for n in range(need, max_take + 1):
                for comb in combinations(cand, n):
                    if dfs(pi + 1, used | set(comb), acc + [True]):
                        return True
            return False
        if len(cand) < need:
            return False
        for comb in combinations(cand, need):
            if dfs(pi + 1, used | set(comb), acc + [True]):
                return True
        return False

    return dfs(0, set(), [])


def _ok_link(cards, spec, ident):
    rating = ident.get("link") or spec.get("link_rating") or 0
    if rating <= 0:
        return False
    total = sum((c["ident"].get("link") or 1)
                if c["ident"]["flags"].get("link") else 1 for c in cards)
    if total != rating:
        return False
    parts = spec.get("parts") or []
    if not parts:
        return False
    if len(parts) == 1:
        return all(_part_ok(c, parts[0]) for c in cards)
    return _assign(cards, parts)


def _ok_xyz(cards, spec, ident):
    parts = spec.get("parts") or []
    if not parts:
        return False
    if any(c.get("token") for c in cards):
        return False
    rank = ident.get("rank") or 0
    if rank:
        if any((c["ident"].get("level") or 0) != rank for c in cards):
            return False
    lv = {c["ident"].get("level") for c in cards}
    if len(lv) != 1:
        return False
    p = parts[0]
    need = max(1, int(p.get("count") or 1))
    if len(cards) < need:
        return False
    return all(_part_ok(c, p) for c in cards)


def _ok_synchro(cards, spec, ident):
    target = ident.get("level") or 0
    if target <= 0:
        return False
    if sum((c["ident"].get("level") or 0) for c in cards) != target:
        return False
    tuners = [c for c in cards if c["ident"]["flags"].get("tuner")]
    if not tuners:
        return False
    parts = spec.get("parts") or []
    if len(parts) >= 2:
        return _assign(cards, parts)
    return any(not c["ident"]["flags"].get("tuner") for c in cards) or \
        len(cards) >= 2


def _ok_fusion(cards, spec, ident):
    parts = spec.get("parts") or []
    if not parts:
        return False
    if len(cards) < sum(max(1, int(p.get("count") or 1)) for p in parts):
        return False
    return _assign(cards, parts)


def material_sets(state, cid, spec=None, limit=6):
    from . import effect_parse as EP
    cs = EP.card_semantics(int(cid))
    spec = spec or cs.get("materials")
    if not spec or not spec.get("parts"):
        return []
    if spec.get("status") == "unmodeled":
        return []
    ident = cs["identity"]
    kind = spec.get("kind")
    board = [x for x in (list(state.mzone) + list(state.emz))
             if x["ident"]["flags"].get("monster")]
    checker = {"link": _ok_link, "xyz": _ok_xyz, "synchro": _ok_synchro,
               "fusion": _ok_fusion}.get(kind)
    if checker is None:
        return []
    out = []
    for n in range(1, min(len(board), 5) + 1):
        for comb in combinations(board, n):
            if checker(list(comb), spec, ident):
                out.append(list(comb))
                if len(out) >= limit:
                    return out
    return out
