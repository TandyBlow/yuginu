"""Generic card filter matching for handtrap resource requirements."""
from experiments.circular_v2.r258 import cardinfo as CI


def HT_filter_match(cid, filt):
    if not filt:
        return True
    m = CI.meta(cid)
    tbits = int(m.get("type") or 0)
    for tg in filt.get("type_groups") or ():
        names = tg.get("names") or ()
        mask = int(tg.get("mask") or 0)
        if mask and not (tbits & mask):
            return False
        for nm in names:
            if nm == "TYPE_EFFECT" and not (tbits & CI.T_EFFECT):
                return False
            if nm == "TYPE_NORMAL" and not (tbits & CI.T_NORMAL):
                return False
    for rg in filt.get("race_groups") or ():
        bits = int(rg.get("bits") or 0)
        if bits and not (int(m.get("race") or 0) & bits):
            return False
    for ag in filt.get("attr_groups") or ():
        bits = int(ag.get("bits") or 0)
        if bits and not (int(m.get("attribute") or 0) & bits):
            return False
    if filt.get("level_eq") is not None:
        if (int(m.get("level") or 0) & 0xff) != int(filt["level_eq"]):
            return False
    scs = filt.get("setcards") or ()
    if scs:
        raw = int(m.get("setcode") or 0)
        low = raw & 0xffff
        scset = {sc & 0xffff for sc in CI.setcodes(cid)} | {low}
        if not any(int(sc) in scset for sc in scs):
            return False
    return True
