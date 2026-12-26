"""Special summon/draw/set move branches (split from forward_moves)."""
from experiments.circular_v2.r251 import cards as C

from . import semantics as SM, sp_once as SPO, state as ST
from .forward_move_common import _add_event, candidate_targets, token_cid


def special_moves(st, step, mv, pool, cid, act, opts):
    op = mv.get("op")
    flt = mv.get("filter") or {}
    frm = [str(x).upper() for x in mv.get("from") or ()]
    selfmv = bool(mv.get("self"))
    src = ST.ZONE_NAMES.get(str(step.get("source_zone") or "").upper(),
                            str(step.get("source_zone") or "").lower())
    if op in ("summon_self", "special_summon_other", "summon_from_hand"):
        if SPO.blocked(st, cid):
            return
        ns = ST.clone(st)
        if op == "special_summon_other" and not frm:
            tok = token_cid(cid)
            if tok is None:
                return
            ns["field"][tok] += 1
            ns["flags"].setdefault("tokens", []).append(tok)
            _add_event(ns, "SPSUMMON_SUCCESS", cid=tok, frm="HAND", to="FIELD",
                       by_effect=True, source=cid, token=True)
            _add_event(ns, "SUMMON_SUCCESS", cid=tok, frm="HAND", to="FIELD",
                       by_effect=True, source=cid, token=True)
            yield ns, dict(step)
            return
        frm_z = ([ST.ZONE_NAMES.get(z, z.lower()) for z in frm] if frm
                 else ([src] if src in ST.ZONES else ["hand"]))
        frm_z = [z for z in frm_z if z in ST.ZONES] or ["hand"]
        for z in frm_z:
            if ST.count_matching(ns, z, cid=cid) > 0:
                if not ST.consume(ns, z, cid, 1):
                    continue
                ns["field"][int(cid)] += 1
                SPO.mark(ns, cid)
                _add_event(ns, "SPSUMMON_SUCCESS", cid=cid, frm=z.upper(),
                           to="FIELD", by_effect=True, source=cid)
                _add_event(ns, "SUMMON_SUCCESS", cid=cid, frm=z.upper(),
                           to="FIELD", by_effect=True, source=cid)
                yield ns, dict(step)
                return
        return
    if op in ("summon_deck", "revive", "special_summon_other"):
        targets_zones = []
        if op == "summon_deck":
            if "DECK" in frm or not frm:
                targets_zones.append(("DECK", "deck"))
            if "HAND" in frm:
                targets_zones.append(("HAND", "hand"))
        else:
            zone = "GRAVE" if "GRAVE" in frm else "DECK"
            targets_zones.append((zone, "grave" if zone == "GRAVE" else "deck"))
        for zone, z in targets_zones:
            res = candidate_targets(pool, flt, st, opts, zone=zone,
                                    cap=opts.get("summon_cap", 8),
                                    monster_only=True)
            for t in res["chosen"]:
                if SPO.blocked(st, t):
                    continue
                ns = ST.clone(st)
                if z == "deck":
                    ST.add_deck_req(ns, t, "summon_target",
                                    "%s 从卡组特殊召唤" % SM.brief(cid)["name"])
                elif z == "grave":
                    if not ST.consume(ns, "grave", t, 1):
                        continue
                else:
                    if not ST.consume(ns, "hand", t, 1):
                        continue
                ns["field"][t] += 1
                SPO.mark(ns, t)
                st2 = dict(step)
                st2["targets"] = list(step.get("targets") or []) + [t]
                if z == "hand":
                    st2["target_zones"] = list(
                        step.get("target_zones") or []) + ["HAND"]
                _add_event(ns, "SPSUMMON_SUCCESS", cid=t, frm=zone, to="FIELD",
                           by_effect=True, source=cid)
                _add_event(ns, "SUMMON_SUCCESS", cid=t, frm=zone, to="FIELD",
                           by_effect=True, source=cid)
                yield ns, st2
        return
    if op == "draw":
        ns = ST.clone(st)
        ns["flags"]["draws"] = int(ns["flags"].get("draws", 0)) + \
            int(mv.get("count") or 1)
        ns["notes"].append("random_draw:%d" % int(mv.get("count") or 1))
        _add_event(ns, "DRAW", cid=None, by_effect=True, source=cid)
        yield ns, dict(step)
        return
    if op == "set_szone":
        ns = ST.clone(st)
        if selfmv:
            for z in ("hand", "grave"):
                if ST.count_matching(ns, z, cid=cid) > 0:
                    ST.consume(ns, z, cid, 1)
                    ns["szone"][int(cid)] += 1
                    _add_event(ns, "SSET", cid=cid, frm=z.upper(), to="SZONE",
                               by_effect=True, source=cid)
                    yield ns, dict(step)
                    return
        return
    if op in ("equip", "overlay", "control_change", "control_swap"):
        return


