"""Cost payment options for forward action application."""
import itertools
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import semantics as SM, state as ST
from .forward_cost_util import (_add_ent, _excl_self, _move_entity,
                                _pick_from_zone)

HAND_KINDS = ("discard", "send_self_to_grave", "banish_self")










def _pay_one(st, pool, cid, act, src_zone, cost, opts):
    kind = cost.get("kind")
    flt = cost.get("filter") or {}
    zones = [str(z).upper() for z in cost.get("zones") or ()]
    cnt = int(cost.get("count") or 1)
    out = []
    if kind in ("send_self_to_grave", "banish_self"):
        z = ST.ZONE_NAMES.get(str(src_zone).upper(), "hand")
        if z not in ("hand", "field", "szone", "grave"):
            return []
        ns = ST.clone(st)
        if not ST.consume(ns, z, cid, 1):
            return []
        dst = "grave" if kind == "send_self_to_grave" else "banished"
        ns[dst][int(cid)] += 1
        ns["events"].append({"kind": "TO_GRAVE" if dst == "grave" else "REMOVED",
                             "cid": int(cid), "from_zone": z.upper(),
                             "to_zone": dst.upper(), "by_effect": False,
                             "source_cid": int(cid), "controller": "self"})
        out.append((ns, [{"cid": int(cid), "zone": z.upper(), "self": True,
                          "kind": kind}]))
        return out
    if kind == "pay_lp":
        ns = ST.clone(st)
        ns["flags"]["lp_paid"] = int(ns["flags"].get("lp_paid", 0)) + 2000 * cnt
        out.append((ns, [{"kind": "pay_lp", "amount": 2000 * cnt}]))
        return out
    if kind == "detach":
        mats = (st.get("flags") or {}).get("xyz_mats") or {}
        have = list(mats.get(str(int(cid))) or ())
        if len(have) < cnt:
            return []
        ns = ST.clone(st)
        take, rest = have[:cnt], have[cnt:]
        nm = ns["flags"].setdefault("xyz_mats", {})
        if rest:
            nm[str(int(cid))] = rest
        else:
            nm.pop(str(int(cid)), None)
        refs = []
        for mc in take:
            ns["grave"][int(mc)] += 1
            refs.append({"cid": int(mc), "zone": "MZONE", "self": False,
                         "kind": "detach"})
        out.append((ns, refs))
        return out
    if kind == "remove_counter" or kind == "select_matching":
        return []
    if kind == "discard":
        z = "hand"
        got = _pick_from_zone(st, pool, flt, "HAND", cid, act, opts,
                              limit=opts.get("cost_pick_limit", 4))
        # concrete cards are consumed; each option yields one discard
        disc_cap = opts.get("cost_discard_cap", 4)
        for ent in got[:max(1, min(disc_cap, len(got)))]:
            ns = ST.clone(st)
            if not _move_entity(ns, ent, "grave"):
                continue
            if ent["sym"]:
                _add_ent(ns, ent, "grave")
            else:
                ns["grave"][int(ent["cid"])] += 1
            ns["events"].append({"kind": "TO_GRAVE", "cid": ent.get("cid"),
                                 "from_zone": "HAND", "to_zone": "GRAVE",
                                 "by_effect": False, "source_cid": int(cid),
                                 "controller": "self", "discard": True})
            out.append((ns, [{"cid": ent.get("cid"), "zone": "HAND",
                              "sym": ent["sym"], "slot": ent["entity"].get("slot")
                              if ent["sym"] else None, "kind": "discard"}]))
        if opts.get("allow_generic_slots", True):
            max_open = int(opts.get("max_opening", ST.MAX_OPENING))
            if opts.get("allow_new_slots", True) and \
                    ST.opening_size(st) < max_open:
                ns = ST.clone(st)
                sid = ST.spend_generic_slot(ns, flt, "grave",
                                            role="cost_discard",
                                            reason="支付%s的丢弃代价" % SM.brief(cid)["name"],
                                            origin="discard_cost")
                if sid is not None:
                    ns["events"].append({"kind": "TO_GRAVE", "cid": None,
                                         "from_zone": "HAND", "to_zone": "GRAVE",
                                         "by_effect": False,
                                         "source_cid": int(cid),
                                         "controller": "self", "discard": True})
                    out.append((ns, [{"cid": None, "zone": "HAND", "sym": True,
                                      "slot": sid, "kind": "discard"}]))
        return out[:opts.get("cost_choice_cap", 8)]
    if kind in ("send_to_grave", "banish", "release", "return_to_deck"):
        dst = {"send_to_grave": "grave", "banish": "banished",
               "release": "grave", "return_to_deck": "deck"}[kind]
        if cost.get("self"):
            z = ST.ZONE_NAMES.get(str(src_zone).upper(), "hand")
            ns = ST.clone(st)
            if not ST.consume(ns, z, cid, 1):
                return []
            if dst in ("grave", "banished"):
                ns[dst][int(cid)] += 1
            ns["events"].append({"kind": "TO_GRAVE" if dst == "grave" else
                                 ("REMOVED" if dst == "banished" else "TO_DECK"),
                                 "cid": int(cid), "from_zone": z.upper(),
                                 "to_zone": dst.upper(), "by_effect": False,
                                 "source_cid": int(cid), "controller": "self"})
            out.append((ns, [{"cid": int(cid), "zone": z.upper(),
                              "self": True, "kind": kind}]))
            return out
        if not zones:
            zones = ["DECK"] if kind == "send_to_grave" else ["MZONE"]
        choices = []
        for z in zones:
            zn = ST.ZONE_NAMES.get(z, z.lower())
            if zn == "deck":
                if kind == "send_to_grave" and cnt == 1:
                    avail = opts.get("deck_avail")
                    cands = [c for c in pool.query(flt, zone="DECK")
                             if ST.count_matching(st, "grave", cid=c) == 0]
                    if avail is not None:
                        used = st.get("deck_req") or {}
                        cands = [c for c in cands
                                 if int(avail.get(c, avail.get(str(c), 0))) >
                                 int(used.get(c, 0))]
                    cands = cands[:opts.get("cost_deck_cap", 4)]
                    cands.sort(key=lambda c: (0 if pool.feat(c)["gy_actions"]
                                              else 1, c))
                    for t in cands[:opts.get("cost_deck_choice_cap", 3)]:
                        choices.append({"deck_cid": t, "zone": "DECK"})
            else:
                ents = _pick_from_zone(st, pool, flt, zn, cid, act, opts,
                                       limit=max(opts.get("cost_pick_limit", 2),
                                                 cnt + 1))
                if cnt > 1:
                    for combo in itertools.combinations(ents, cnt):
                        choices.append({"ents": list(combo), "zone": zn})
                else:
                    for ent in ents:
                        choices.append({"ents": [ent], "zone": zn})
        for ch in choices[:opts.get("cost_choice_cap", 6)]:
            ns = ST.clone(st)
            if "deck_cid" in ch:
                t = int(ch["deck_cid"])
                ST.add_deck_req(ns, t, "cost", "支付%s的%s代价（从卡组）" %
                                (SM.brief(cid)["name"], kind))
                ns["grave"][t] += 1
                ref = {"cid": t, "zone": "DECK", "kind": kind}
                ns["events"].append({"kind": "TO_GRAVE", "cid": t,
                                     "from_zone": "DECK", "to_zone": "GRAVE",
                                     "by_effect": False,
                                     "source_cid": int(cid),
                                     "controller": "self"})
                out.append((ns, [ref]))
                continue
            refs, ok = [], True
            for ent in ch["ents"]:
                if not _move_entity(ns, ent, dst):
                    ok = False
                    break
                if ent["sym"]:
                    if dst in ("grave", "banished"):
                        _add_ent(ns, ent, dst)
                elif dst in ("grave", "banished"):
                    ns[dst][int(ent["cid"])] += 1
                refs.append({"cid": ent.get("cid"),
                             "zone": ent["zone"].upper(),
                             "sym": ent["sym"],
                             "slot": ent["entity"].get("slot")
                             if ent["sym"] else None,
                             "kind": kind})
                ns["events"].append({"kind": "TO_GRAVE",
                                     "cid": ent.get("cid"),
                                     "from_zone": ent["zone"].upper(),
                                     "to_zone": "GRAVE", "by_effect": False,
                                     "source_cid": int(cid),
                                     "controller": "self"})
            if ok:
                out.append((ns, refs))
        return out[:opts.get("cost_choice_cap", 6)]
    return []


def cost_options(st, pool, cid, act, src_zone, opts):
    """Cartesian product of all cost payments for an action (capped)."""
    costs = act.get("costs") or []
    if not costs:
        return [(st, [])]
    cap = int(opts.get("cost_option_cap", 12))
    frontier = [(st, [])]
    for cost in costs:
        nxt = []
        for s, refs in frontier:
            for ns, nrefs in _pay_one(s, pool, cid, act, src_zone, cost, opts):
                nxt.append((ns, refs + nrefs))
                if len(nxt) >= cap:
                    break
            if len(nxt) >= cap:
                break
        frontier = nxt
        if not frontier:
            return []
    return frontier[:cap]
