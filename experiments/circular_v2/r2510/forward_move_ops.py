"""Main zone move branches for forward actions."""
from experiments.circular_v2.r251 import cards as C

from . import equip as EQ, semantics as SM, state as ST
from .forward_move_common import (_add_event, _concrete_hand_choices,
                                  candidate_targets, useful_score)
from .forward_move_special import special_moves


def _apply_move(st, step, mv, pool, cid, act, opts):
    """Yield (state, step) for one move."""
    op = mv.get("op")
    flt = mv.get("filter") or {}
    frm = [str(x).upper() for x in mv.get("from") or ()]
    selfmv = bool(mv.get("self"))
    src = ST.ZONE_NAMES.get(str(step.get("source_zone") or "").upper(),
                            str(step.get("source_zone") or "").lower())
    if op == "equip_self":
        tgts = [v for k, v in ST.matching_in(st, "field", flt or {})
                if k == "cid"]
        zones = ([ST.ZONE_NAMES.get(z, z.lower()) for z in frm] if frm
                 else [src])
        zones = [z for z in zones if z in ST.ZONES] or ["field"]
        for t in tgts[:opts.get("target_cap", 10)]:
            for z in zones:
                if ST.count_matching(st, z, cid=cid) <= 0:
                    continue
                ns = ST.clone(st)
                ST.consume(ns, z, cid, 1)
                ns["szone"][int(cid)] += 1
                ns["flags"].setdefault("equips", []).append(
                    {"equip": int(cid), "target": int(t), "from": z.upper()})
                st2 = dict(step)
                st2["targets"] = list(step.get("targets") or []) + [t]
                _add_event(ns, "EQUIPPED", cid=cid, frm=z.upper(),
                           to="SZONE", source=cid)
                yield ns, st2
                break
        return
    if op in ("search", "to_hand") and "DECK" in frm:
        res = candidate_targets(pool, flt, st, opts, cap=opts.get("search_cap", 12))
        for t in res["chosen"]:
            ns = ST.clone(st)
            if ST.count_matching(ns, "hand", cid=t) + \
                    ST.count_matching(ns, "field", cid=t) >= 3:
                continue
            ST.add_deck_req(ns, t, "search_target",
                            "%s 检索/加入手卡" % SM.brief(cid)["name"])
            ns["hand"][t] += 1
            st2 = dict(step)
            st2["search"] = list(step.get("search") or []) + [t]
            st2["_cand_total"] = res["n_total"]
            st2["_cand_trunc"] = res["truncated"]
            _add_event(ns, "SEARCHED", cid=t, frm="DECK", to="HAND",
                       source=cid)
            _add_event(ns, "TO_HAND", cid=t, frm="DECK", to="HAND",
                       source=cid)
            yield ns, st2
        return
    if op == "send_to_grave" and "DECK" in frm:
        res = candidate_targets(pool, flt, st, opts, cap=opts.get("dump_cap", 8))
        for t in res["chosen"]:
            ns = ST.clone(st)
            ST.add_deck_req(ns, t, "dump_target",
                            "%s 从卡组送去墓地" % SM.brief(cid)["name"])
            ns["grave"][t] += 1
            st2 = dict(step)
            st2["targets"] = list(step.get("targets") or []) + [t]
            _add_event(ns, "TO_GRAVE", cid=t, frm="DECK", to="GRAVE",
                       by_effect=True, source=cid)
            yield ns, st2
        return
    if op in ("discard", "discard_effect") and "HAND" in frm:
        got = ST.matching_in(st, "hand", flt or {})
        choices = []
        for k, v in got:
            if k == "cid":
                choices.append({"cid": v, "sym": False})
            else:
                choices.append({"cid": None, "sym": True,
                                "ent": st["symbolic"]["hand"][v]})
        ch_cap = int(opts.get("discard_choice_cap", 6))
        for ch in choices if ch_cap <= 0 else choices[:ch_cap]:
            ns = ST.clone(st)
            if ch["sym"]:
                try:
                    ns["symbolic"]["hand"].remove(ch["ent"])
                except ValueError:
                    continue
                cid_used = ch["ent"].get("slot")
                if cid_used is not None and \
                        ch["ent"].get("origin") == "opening":
                    ST.mark_slot_spent(ns, cid_used)
                ns["symbolic"]["grave"].append(dict(ch["ent"]))
                st2 = dict(step)
                st2["discard"] = list(step.get("discard") or []) + [None]
                st2["discard_slot"] = cid_used
                _add_event(ns, "TO_GRAVE", cid=None, frm="HAND", to="GRAVE",
                           by_effect=True, source=cid, discard=True)
                yield ns, st2
            else:
                if not ST.consume(ns, "hand", ch["cid"], 1):
                    continue
                ns["grave"][ch["cid"]] += 1
                st2 = dict(step)
                st2["discard"] = list(step.get("discard") or []) + [ch["cid"]]
                _add_event(ns, "TO_GRAVE", cid=ch["cid"], frm="HAND",
                           to="GRAVE", by_effect=True, source=cid,
                           discard=True)
                yield ns, st2
        if opts.get("allow_generic_slots", True) and \
                opts.get("allow_new_slots", True) and \
                ST.opening_size(st) < int(opts.get("max_opening", ST.MAX_OPENING)):
            for _kind, sid in [("new", None)]:
                ns = ST.clone(st)
                sid = ST.spend_generic_slot(
                    ns, flt, "grave", role="discard_effect",
                    reason="%s 后续丢弃代价（任意卡）" % SM.brief(cid)["name"],
                    origin="discard_effect")
                if sid is None:
                    continue
                st2 = dict(step)
                st2["discard"] = list(step.get("discard") or []) + [None]
                st2["discard_slot"] = sid
                _add_event(ns, "TO_GRAVE", cid=None, frm="HAND", to="GRAVE",
                           by_effect=True, source=cid, discard=True)
                yield ns, st2
        return
    if op in ("send_to_grave", "banish", "to_deck", "destroy", "release",
              "to_hand") and ("GRAVE" in frm or "REMOVED" in frm or
                              "MZONE" in frm or "HAND" in frm or
                              "ONFIELD" in frm or (selfmv and not frm)):
        if selfmv and (not frm or "GRAVE" in frm or "MZONE" in frm or
                       "HAND" in frm or "SZONE" in frm):
            zones = ([ST.ZONE_NAMES.get(z, z.lower()) for z in frm] if frm
                     else ([src] if src in ST.ZONES else []))
            zones = [z for z in zones if z in ST.ZONES]
            for z in zones:
                if ST.count_matching(st, z, cid=cid) > 0:
                    ns = ST.clone(st)
                    if not ST.consume(ns, z, cid, 1):
                        continue
                    if op == "to_deck":
                        pass
                    elif op == "banish":
                        ns["banished"][int(cid)] += 1
                    elif op == "to_hand":
                        ns["hand"][int(cid)] += 1
                    else:
                        ns["grave"][int(cid)] += 1
                    _add_event(ns, {"banish": "REMOVED", "to_deck": "TO_DECK",
                                    "to_hand": "TO_HAND"}.get(op, "TO_GRAVE"),
                               cid=cid, frm=z.upper(), to=op.upper(),
                               source=cid)
                    yield ns, dict(step)
                    break
            return
        zones = [ST.ZONE_NAMES.get(z, z.lower()) for z in frm
                 if z in ("GRAVE", "REMOVED", "MZONE", "ONFIELD", "HAND")]
        targets = []
        for z in zones:
            for k, v in ST.matching_in(st, z, flt or {}):
                if k == "cid":
                    targets.append({"cid": v, "z": z, "sym": False})
        for t in targets[:opts.get("target_cap", 10)]:
            ns = ST.clone(st)
            if not ST.consume(ns, t["z"], t["cid"], 1):
                continue
            if op == "banish":
                ns["banished"][t["cid"]] += 1
            elif op == "to_hand":
                if C.is_extra(t["cid"]):
                    if int(ns["extra_req"].get(t["cid"], 0)) > 0:
                        ns["extra_req"][t["cid"]] -= 1
                        if ns["extra_req"][t["cid"]] <= 0:
                            del ns["extra_req"][t["cid"]]
                else:
                    ns["hand"][t["cid"]] += 1
            elif op == "to_deck":
                if C.is_extra(t["cid"]) and \
                        int(ns["extra_req"].get(t["cid"], 0)) > 0:
                    ns["extra_req"][t["cid"]] -= 1
                    if ns["extra_req"][t["cid"]] <= 0:
                        del ns["extra_req"][t["cid"]]
            else:
                ns["grave"][t["cid"]] += 1
            st2 = dict(step)
            st2["targets"] = list(step.get("targets") or []) + [t["cid"]]
            _add_event(ns, {"banish": "REMOVED", "to_deck": "TO_DECK",
                            "to_hand": "TO_HAND", "destroy": "DESTROYED",
                            "release": "RELEASED"}.get(op, "TO_GRAVE"),
                       cid=t["cid"], frm=t["z"].upper(),
                       to="GRAVE" if op != "banish" else "REMOVED",
                       by_effect=True, source=cid)
            yield ns, st2
        return
    for ns, st2 in special_moves(st, step, mv, pool, cid, act, opts):
        yield ns, st2
