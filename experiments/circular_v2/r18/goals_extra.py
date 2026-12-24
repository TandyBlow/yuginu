"""Extra-deck feasibility and optimistic ATK bounds for goal evaluation."""
from . import v2_features as VF


def _synchro_ok(mz, level):
    n = len(mz)
    tuners = [VF.meta(c["code"])["tuner"] for c in mz]
    if n < 2 or not any(tuners):
        return None
    lvls = [VF.meta(c["code"])["level"] for c in mz]
    atks = [VF.meta(c["code"])["atk_eff"] for c in mz]
    best = None
    for mask in range(1, 1 << n):
        if mask.bit_count() < 2:
            continue
        if not any(tuners[i] for i in range(n) if mask >> i & 1):
            continue
        if not any((not tuners[i]) for i in range(n) if mask >> i & 1):
            continue
        if sum(lvls[i] for i in range(n) if mask >> i & 1) == level:
            cost = sum(atks[i] for i in range(n) if mask >> i & 1)
            if best is None or cost < best:
                best = cost
    return best


def _link_mats_cost(mz, need):
    mats = len(mz)
    if mats < 2:
        return None
    extra = sum(1 for c in mz if VF.meta(c["code"])["link"])
    if need > mats + extra - 1:
        return None
    atks = sorted(VF.meta(c["code"])["atk_eff"] for c in mz)
    k = max(1, min(len(atks), need))
    return sum(atks[:k])


def _xyz_mats_cost(mz, lvls):
    best = None
    for i in range(len(mz)):
        for j in range(i + 1, len(mz)):
            if lvls[i] == lvls[j]:
                cost = (VF.meta(mz[i]["code"])["atk_eff"] +
                        VF.meta(mz[j]["code"])["atk_eff"])
                if best is None or cost < best:
                    best = cost
    return best


def _faceup_mz(obs, player):
    out = []
    for c in obs["zones"][str(player)].get("mzone", []):
        if not c.get("code"):
            continue
        if not (c.get("position", 1) & 0x5):
            continue
        out.append(c)
    return out


def feasible_extra(obs, player, deck_feats=None):
    """Extra-deck monsters reachable from face-up materials, with mat cost."""
    codes = [c.get("code") for c in
             obs["zones"][str(player)].get("extra", []) if c.get("code")]
    if not codes and deck_feats:
        codes = list(deck_feats.get("extra", []))
    if not codes:
        return []
    mz = _faceup_mz(obs, player)
    lvls = [VF.meta(c["code"])["level"] for c in mz]
    out = []
    for cid in codes:
        m = VF.meta(cid)
        if m["atk_eff"] <= 0:
            continue
        mats_atk = None
        if m["link"]:
            mats_atk = _link_mats_cost(mz, max(1, m["level"]))
        elif m["xyz"]:
            mats_atk = _xyz_mats_cost(mz, lvls)
        elif m["synchro"]:
            mats_atk = _synchro_ok(mz, m["level"])
        if mats_atk is not None:
            out.append((cid, m, mats_atk))
    return out


def extra_potential(obs, player, deck_feats=None):
    """Optimistic ATK reachable from own extra deck given field materials."""
    cands = feasible_extra(obs, player, deck_feats)
    if not cands:
        return 0, None
    cid, m, _ = max(cands, key=lambda x: x[1]["atk_eff"])
    return m["atk_eff"], cid


def extra_gain(obs, player, deck_feats=None):
    cands = feasible_extra(obs, player, deck_feats)
    if not cands:
        return 0, None
    cid, m, mats_atk = max(cands, key=lambda x: x[1]["atk_eff"] - x[2])
    return max(0, m["atk_eff"] - mats_atk), cid
