"""Formal initial state and branch helpers."""
from experiments.circular_v2.r2510 import state as ST

from experiments.circular_v2.r25101 import formal_patch as FP


def make_initial(target, extra_slots=(), extra_cids=()):
    st = ST.new_state()
    st["turn"] = 1
    st["phase"] = "MAIN1"
    st["pending"] = []
    ST.add_slot(st, cid=int(target), role="target",
                reason="目标卡「%s」" % FP.C.name(int(target)))
    for flt in extra_slots:
        ST.add_slot(st, cid=None, flt=flt or {}, role="extra_opening",
                    reason="额外起手（由后续需求约束）")
    for cid in extra_cids:
        ST.add_slot(st, cid=int(cid), role="provider_seed",
                    reason="后向推导候选")
    return st


def branch_of(st):
    for s in st.get("steps") or ():
        if s.get("op") in ("activate", "trigger") and s.get("card"):
            return "first:%d:%s" % (
                int(s["card"]), ",".join(str(x) for x in
                                         (s.get("search") or ())))
    return "root"


def _route_interesting(st):
    if st["field"] or st["extra_req"]:
        return True
    if st["hand"] and len(st["steps"]) > 1:
        return True
    return bool(st["pending"]) and len(st["steps"]) > 1
