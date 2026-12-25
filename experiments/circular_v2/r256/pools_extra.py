"""Extra-deck candidate shortlist (Xyz solver-supported + link/fusion samples)."""
import random

from experiments.circular_v2.r251 import procedures as PR

from . import pools_parts as PP


def _kind_of(typ):
    if int(typ) & 0x800000:
        return "xyz"
    if int(typ) & 0x4000000:
        return "link"
    if int(typ) & 0x2000:
        return "synchro"
    if int(typ) & 0x40:
        return "fusion"
    return "other"


def extra_candidates(seed=256):
    ex = PP.extra_indexed()
    math_ex, cyb_xyz, rank4, unsupported = [], [], [], []
    for r in ex:
        cid, typ, race, lv = int(r[0]), int(r[1]), int(r[3]), int(r[2] or 0)
        kind = _kind_of(typ)
        if kind == "xyz":
            if PP.setcode_lane(r[5], 0x132) and lv == 4:
                math_ex.append(cid)
            elif race == 16777216 and lv == 4:
                cyb_xyz.append(cid)
            elif lv == 4:
                rank4.append(cid)
        elif race == 16777216 or PP.setcode_lane(r[5], 0x132):
            unsupported.append(cid)
    rng = random.Random(int(seed))
    for lst in (cyb_xyz, rank4, unsupported):
        lst.sort()
        rng.shuffle(lst)
    chosen, seen = [], set()

    def valid_xyz(cid):
        if cid in seen:
            return False
        proc = PR.procedure(cid)
        return (proc.get("kind") == "xyz" and proc.get("level") == 4
                and isinstance(proc.get("count"), int)
                and proc["count"] <= 3)

    def take(cands, n, check=None):
        got = 0
        for cid in cands:
            if got >= n:
                break
            if cid in seen:
                continue
            if check and not check(cid):
                continue
            chosen.append(cid)
            seen.add(cid)
            got += 1
        return got

    take(math_ex, 12, valid_xyz)
    take(cyb_xyz, 12, valid_xyz)
    take(rank4, 10, valid_xyz)
    need = 24 - len(chosen)
    if need > 0:
        take(unsupported + rank4, need)
    return chosen[:24]
