"""Generic card profile: effects -> needs/supplies/outputs/conditions/locks."""
from functools import lru_cache

from experiments.circular_v2.r22 import card_meta as CM
from experiments.circular_v2.r23 import effect_parse_api as EP
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r251 import actions as ACT

from . import model as M, paths as P
from . import profile_rules as R


from .profile_parts import (_zones, _demand_to_need, _has_need,
    _add_action_costs, _effect_outputs, _normal_summonable,
    _is_hand_trap, _setcodes)

@lru_cache(maxsize=4096)
def profile(cid):
    cid = int(cid)
    base = P.base_cid(cid)
    sem = EP.card_semantics(cid)
    ident = sem.get("identity") or ID.identity(cid)
    meta = CM.meta(cid)
    desc = ident.get("desc") or meta.get("desc") or ""
    actions = ACT.card_actions(cid)
    caps_by_eid = {}
    for a in actions:
        caps_by_eid.setdefault(a.get("effect") or "?", []).extend(
            R.action_caps(a))
    needs_by_eid, supplies, output_rows, locks, eff_meta = {}, [], [], [], []
    cond_all = set()
    for eff in sem.get("effects") or []:
        eid = eff.get("eid") or "?"
        text = R.effect_clause(desc, eff.get("desc_idx"))
        conds = R.condition_tags(eff, text)
        eff_sups = eff.get("supplies") or []
        exo = R.exogenous(conds) or any(bool(s.get("needs_window"))
                                        for s in eff_sups)
        cond_all.update(conds)
        bucket = needs_by_eid.setdefault(eid, [])
        for d in eff.get("demands") or ():
            bucket.extend(_demand_to_need(cid, eid, d, "r23_semantics"))
        supply_items = []
        for s in eff.get("supplies") or ():
            zones = _zones(s.get("zones"))
            own = s.get("owner") or "self"
            filt = s.get("filter") or {}
            rnd = bool(s.get("random"))
            supplies.append(M.supply(cid, eid, s.get("kind") or "unknown",
                                     zones, filt, s.get("count") or 1, rnd,
                                     own, s.get("type") or "",
                                     "r23_semantics"))
            outs = R.supply_outputs(s.get("kind") or "unknown", zones,
                                    s.get("type") or "", own, rnd)
            supply_items.append((s, outs, exo))
        output_rows.extend(_effect_outputs(
            cid, eff, eid, conds, exo, supply_items,
            caps_by_eid.get(eid, [])))
        for lk in eff.get("locks") or ():
            locks.append({"cid": cid, "eid": eid, "lock": lk})
        eff_meta.append({"eid": eid, "kind": eff.get("kind"),
                         "zones": _zones(eff.get("zones")),
                         "trigger_like": bool(eff.get("trigger_like")),
                         "trigger_subject_self": bool(
                             eff.get("trigger_subject_self")),
                         "trigger_events": list(
                             eff.get("trigger_events") or ()),
                         "trigger_cond_name": eff.get("trigger_cond_name"),
                         "count_limit": eff.get("count_limit"),
                         "hopt_key": eff.get("hopt_key"),
                         "conditions": conds, "unmodeled": [u.get("kind")
                                                            for u in
                                                            eff.get("unmodeled")
                                                            or ()]})
    _add_action_costs(cid, needs_by_eid, actions, "cost")
    _add_action_costs(cid, needs_by_eid, actions, "req")
    needs = [n for eid in needs_by_eid for n in needs_by_eid[eid]]
    realized = sorted({o["tag"] for o in output_rows if o["realized"]})
    conditional = sorted({o["tag"] for o in output_rows if o["conditional"]})
    flags = {
        "is_extra": bool((meta.get("type") or 0) & (
            0x40 | 0x2000 | 0x800000 | 0x4000000)),
        "normal_summonable": _normal_summonable(cid),
        "self_special": any(s["kind"] == "self_summon" for s in supplies),
        "searcher": any(s["kind"] == "search" for s in supplies),
        "deck_summoner": any(s["kind"] == "summon" and "deck" in s["zones"]
                             for s in supplies),
        "negate": any(o["tag"] == "negate" for o in output_rows),
        "removal": any(o["tag"] == "removal" for o in output_rows),
        "hand_rip": any(o["tag"] == "hand_rip" for o in output_rows),
        "hand_trap": _is_hand_trap(sem, output_rows),
        "has_reveal_need": any(n["kind"] == "reveal" for n in needs),
    }
    return {
        "cid": cid, "base": base, "name": P.name(cid),
        "type": int(meta.get("type") or 0),
        "race": meta.get("race"), "attribute": meta.get("attribute"),
        "attr_name": meta.get("attr_name"), "race_name": meta.get("race_name"),
        "level": meta.get("level"), "atk": meta.get("atk"),
        "def": meta.get("def"), "setcodes": _setcodes(meta.get("setcode")),
        "desc": desc,
        "outputs": {"realized": realized, "conditional": conditional},
        "output_rows": output_rows, "needs": needs, "supplies": supplies,
        "locks": locks, "all_locks": sem.get("all_locks") or [],
        "conditions": sorted(cond_all), "effects": eff_meta, "flags": flags,
        "materials": sem.get("materials"),
        "procedures": sem.get("procedures") or [],
        "indexed": bool(sem.get("indexed")),
        "status": "ok" if sem.get("effects") else "no_semantics",
    }



def short_summary(cid):
    pr = profile(cid)
    return {"cid": pr["cid"], "name": pr["name"], "realized": pr["outputs"][
        "realized"], "conditional": pr["outputs"]["conditional"],
        "needs": [(n["kind"], n["zones"], R.attr_names(n["filter"]))
                  for n in pr["needs"]],
        "sups": [(s["kind"], s["zones"]) for s in pr["supplies"]],
        "flags": [k for k, v in pr["flags"].items() if v]}
