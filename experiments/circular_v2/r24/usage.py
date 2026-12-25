"""Per-entity contribution of each initial hand card (R24 P0 s8)."""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID

from .usage_tags import USE_TAGS, _record_uses


def analyze_usage(res, start_state, max_records=12):
    uids = [x["uid"] for x in start_state.hand if x.get("cid", 0) > 0]
    cid_of = {x["uid"]: x["cid"] for x in start_state.hand}
    recs = [r for r in res.get("records") or ()
            if not r.get("path_stochastic")]
    recs_sorted = sorted(recs, key=lambda r: (
        -r["capability"]["cap_count"], r["depth"]))[:max_records]
    agg = {u: set() for u in uids}
    used_in = {u: 0 for u in uids}
    backup = set()
    for r in recs_sorted:
        ru = _record_uses(r, uids)
        for u in uids:
            agg[u] |= ru[u]
            if ru[u] & {"independent_starter", "indirect_starter",
                        "provides_field", "provides_search",
                        "provides_material", "provides_hand_cost",
                        "provides_specific_cost", "provides_grave_resource",
                        "provides_terminal", "provides_extra_normal",
                        "provides_support", "provides_activation_condition",
                        "provides_reveal"}:
                used_in[u] += 1
        first = (r.get("actions") or [{}])[0] if r.get("actions") else {}
        if r["capability"]["effective"] and first.get("uid") in agg:
            if first.get("type") in ("activate", "normal_summon"):
                backup.add(first.get("uid"))
    init_acts = AC.enumerate_actions(start_state)
    initial_actors = {a.get("inst_uid") for a in init_acts}
    budget_cut = bool(res.get("truncated", {}).get("budget"))
    out = {}
    for u in uids:
        tags = set(agg[u])
        used = used_in[u] > 0
        if not used:
            if u in initial_actors:
                tags.add("blocked_by_conflict")
            else:
                tags.add("no_legal_use_found")
        if u in backup and not (tags & {"independent_starter",
                                       "indirect_starter"}):
            tags.add("backup_starter")
        if "followup" in tags and not used:
            tags.add("unused_but_useful")
        out[str(u)] = {
            "uid": u, "cid": cid_of[u], "name": ID.name(cid_of[u]),
            "uses": [t for t in USE_TAGS if t in tags],
            "used_in_records": used_in[u],
            "used": used,
            "budget_limited_unknown": bool(budget_cut and not used),
        }
    return {"entities": out, "records_considered": len(recs_sorted),
            "budget_exhausted": budget_cut,
            "note": "use tags come from realized traces; absence is bounded."}
