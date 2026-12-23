"""V2 full-pool audit core."""
import json
import sqlite3
from collections import Counter

from . import common
from .v2_audit_util import _nonempty_filter, handler_roles

V2_DB = "D:/others/yuginu/script_model/_out/v2.sqlite3"


def audit(limit=None):
    v2 = sqlite3.connect(V2_DB)
    status = dict(((k + ":" + s), n) for k, s, n in v2.execute(
        "select kind,status,count(*) from v2_script group by kind,status"))
    meta = dict(v2.execute("select key,value from meta").fetchall())
    scripts = v2.execute(
        "select count(*),sum(unexplained),sum(rt_det),"
        "sum(case when unexplained>0 then 1 else 0 end),"
        "sum(case when rt_det>0 then 1 else 0 end) "
        "from v2_script where kind='card'").fetchone()
    v2.close()
    cdb = sqlite3.connect(str(common.ROOT / "cards.cdb"))
    n_cards_db = cdb.execute("select count(*) from datas").fetchone()[0]
    cdb.close()
    idx = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    rows = idx.execute("select card_id,json from card order by card_id")
    if limit:
        rows = rows.fetchall()[:int(limit)]
    c = Counter()
    kinds = Counter()
    event_codes = Counter()
    special_codes = Counter()
    properties = Counter()
    preds = Counter()
    pred_roles = Counter()
    ops = Counter()
    prov_kinds = Counter()
    req_kinds = Counter()
    caps = Counter()
    restrictions = Counter()
    passive_codes = Counter()
    unresolved_codes = Counter()
    filter_keys = Counter()
    filters_nonempty = 0
    predicate_goals = 0
    cards_with_unres = 0
    cards_complete_extract = 0
    cards_rt = 0
    cards_effects = 0
    count_limits = 0
    count_limit_groups = 0
    delayed_like = 0
    mandatory_counts = Counter()
    examples = {}
    for cid, blob in rows:
        card = json.loads(blob)
        c["cards"] += 1
        effs = card.get("effects") or []
        if not effs:
            c["cards_no_effects"] += 1
        if card.get("v2_status") == "complete":
            c["v2_complete_cards"] += 1
        else:
            c["v2_partial_cards"] += 1
        unres = card.get("unresolved") or []
        if unres:
            cards_with_unres += 1
            for u in unres:
                unresolved_codes[str(u)] += 1
        else:
            cards_complete_extract += 1
        if card.get("rt_det"):
            cards_rt += 1
        for eff in effs:
            c["effects"] += 1
            eid = eff.get("effect_id")
            k = eff.get("kind")
            kinds[k] += 1
            for ev in eff.get("event_codes") or ():
                event_codes[ev] += 1
            for sc in eff.get("special_codes") or ():
                special_codes[sc] += 1
            for p in eff.get("properties") or ():
                properties[p] += 1
            if eff.get("count_limit") is not None:
                count_limits += 1
            if eff.get("count_limit_group") is not None:
                count_limit_groups += 1
            if "EFFECT_FLAG_DELAY" in (eff.get("properties") or ()):
                delayed_like += 1
            mand = eff.get("mandatory")
            mandatory_counts[str(mand)] += 1
            handlers = eff.get("handlers") or {}
            for role in handler_roles(eff):
                c["handler_" + role] += 1
            for r in eff.get("requirements") or ():
                rk = r.get("kind")
                req_kinds[rk] += 1
                if rk == "exists_card":
                    f = r.get("filter") or {}
                    if _nonempty_filter(f):
                        filters_nonempty += 1
                        for fk, fv in f.items():
                            if fv:
                                filter_keys[fk] += 1
                    if r.get("min_count") not in (None, 1):
                        c["exists_min_count_gt1"] += 1
                elif rk in ("event", "event_any"):
                    c["event_reqs"] += 1
                    if r.get("actor") == "opponent":
                        c["event_req_actor_opponent"] += 1
                    elif r.get("actor") == "any":
                        c["event_req_actor_any"] += 1
                elif rk == "trap_ready":
                    c["trap_ready_reqs"] += 1
                elif rk == "self_location":
                    c["self_location_reqs"] += 1
                elif rk == "cost":
                    c["cost_reqs"] += 1
                if rk in ("numeric_check", "location_count", "chain_info",
                          "check_event", "environment", "player_affected",
                          "lp_check", "turn_count", "chain_check",
                          "event_reason", "event_actor"):
                    predicate_goals += 1
                    preds[rk] += 1
                    pred_roles[str(r.get("role"))] += 1
            for p in eff.get("provisions") or ():
                pk = p.get("kind")
                prov_kinds[pk] += 1
                if pk == "op":
                    ops[p.get("op")] += 1
                elif pk == "capability":
                    caps[p.get("name")] += 1
                elif pk == "restriction":
                    restrictions[p.get("name")] += 1
                elif pk == "passive_effect":
                    passive_codes[p.get("code")] += 1
            for u in eff.get("unresolved") or ():
                unresolved_codes[json.dumps(u, sort_keys=True,
                                            ensure_ascii=False)] += 1
        if not examples.get("sample_card"):
            examples["sample_card"] = cid
    idx.close()
    return {
        "v2": {"status": status, "meta": meta,
               "card_scripts": scripts[0],
               "unexplained_sum": scripts[1],
               "cards_with_unexplained": scripts[3],
               "rt_det_sum": scripts[2],
               "cards_with_rt_det": scripts[4],
               "cards_cdb_total": n_cards_db,
               "cards_in_v2": scripts[0]},
        "index_audit": {
            "cards": c["cards"], "cards_no_effects": c["cards_no_effects"],
            "effects": c["effects"],
            "effects_with_operations_handler": c.get(
                "handler_operation", 0),
            "effects_with_condition_handler": c.get("handler_condition", 0),
            "effects_with_cost_handler": c.get("handler_cost", 0),
            "effects_with_target_handler": c.get("handler_target", 0),
            "handler_value": c.get("handler_value", 0),
            "effect_kinds": dict(kinds.most_common()),
            "mandatory_counts": dict(mandatory_counts),
            "event_codes_top": dict(event_codes.most_common(40)),
            "special_codes_top": dict(special_codes.most_common(40)),
            "properties_top": dict(properties.most_common(30)),
            "count_limit_present": count_limits,
            "count_limit_group_present": count_limit_groups,
            "delay_flag_present": delayed_like,
            "requirement_kinds": dict(req_kinds.most_common()),
            "provision_kinds": dict(prov_kinds.most_common()),
            "op_top": dict(ops.most_common(50)),
            "capability_counts": dict(caps.most_common()),
            "restriction_counts": dict(restrictions.most_common()),
            "passive_effect_top": dict(passive_codes.most_common(30)),
            "predicates": dict(preds.most_common()),
            "predicate_roles": dict(pred_roles.most_common()),
            "predicate_goals": predicate_goals,
            "filters_nonempty": filters_nonempty,
            "filter_keys": dict(filter_keys.most_common()),
            "exists_min_count_gt1": c.get("exists_min_count_gt1", 0),
            "event_reqs": c.get("event_reqs", 0),
            "event_req_actor_opponent": c.get(
                "event_req_actor_opponent", 0),
            "event_req_actor_any": c.get("event_req_actor_any", 0),
            "trap_ready_reqs": c.get("trap_ready_reqs", 0),
            "self_location_reqs": c.get("self_location_reqs", 0),
            "cost_reqs": c.get("cost_reqs", 0),
            "cards_with_unresolved": cards_with_unres,
            "cards_complete_extract": cards_complete_extract,
            "cards_with_rt_det_attr": cards_rt,
            "unresolved_codes_top": dict(
                unresolved_codes.most_common(40)),
        },
    }
