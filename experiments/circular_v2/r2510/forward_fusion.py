"""Fusion-effect application (split from forward_moves)."""
from experiments.circular_v2.r251 import cards as C

from . import extra as EX, semantics as SM, sp_once as SPO, state as ST
from .forward_move_common import _add_event, useful_score


def fusion_apply(st, step, pool, cid, act, opts):
    if not opts.get("allow_extra", True):
        return []
    fus = act.get("fusion") or {}
    targets = EX.extra_targets_for_effect(pool, act)
    targets = [t for t in targets
               if (not opts.get("extra_pool") or t in opts["extra_pool"]) and
               not EX.summon_blocked(t)]
    extra_avail = opts.get("extra_avail")
    if extra_avail is not None:
        targets = [t for t in targets
                   if int(extra_avail.get(t, extra_avail.get(str(t), 0))) >
                   int(st["extra_req"].get(t, 0))]
    targets.sort(key=lambda t: (-useful_score(pool, t), t))
    cap = opts.get("fusion_target_cap", 20)
    result_cap = opts.get("fusion_result_cap", 32)
    out = []
    for tgt in targets[:cap]:
        if SPO.blocked(st, tgt):
            continue
        combos = EX.combo_refs_for_fusion_effect(pool, st, act, tgt,
                                                 cap=opts.get("combo_cap", 6))
        for refs in combos:
            ns = ST.clone(st)
            if not EX.consume_materials(ns, refs):
                continue
            mz = fus.get("material_to", "GRAVE")
            for r in refs:
                if r.get("cid") is not None:
                    rc = int(r["cid"])
                    if mz == "DECK" or (C.type_bits(rc) & 0x4000):
                        pass
                    else:
                        ns["grave"][rc] += 1
                        _add_event(ns, "TO_GRAVE", cid=rc,
                                   frm=str(r.get("zone") or "").upper(),
                                   to="GRAVE", by_effect=True,
                                   source=cid, material=True)
            ns["field"][int(tgt)] += 1
            SPO.mark(ns, tgt)
            ST.add_extra_req(ns, tgt, "fusion_target",
                             "%s 融合召唤" % SM.brief(cid)["name"],
                             extra=True)
            st2 = dict(step)
            st2["target"] = int(tgt)
            st2["materials"] = [r.get("cid") for r in refs]
            st2["material_zones"] = [r.get("zone") for r in refs]
            st2["material_slots"] = [
                (r.get("sym") or {}).get("slot") if r.get("sym") else None
                for r in refs]
            _add_event(ns, "SPSUMMON_SUCCESS", cid=tgt, frm="EXTRA",
                       to="FIELD", by_effect=True, source=cid, fusion=True)
            _add_event(ns, "SUMMON_SUCCESS", cid=tgt, frm="EXTRA", to="FIELD",
                       by_effect=True, source=cid, fusion=True)
            _add_event(ns, "FUSION_SUMMONED", cid=tgt, frm="EXTRA",
                       to="FIELD", by_effect=True, source=cid)
            out.append((ns, st2))
            if len(out) >= result_cap:
                return out
    return out
