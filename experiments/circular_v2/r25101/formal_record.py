"""Formal route recording, narration and first-layer summaries."""
import hashlib

from experiments.circular_v2.r2510 import semantics as SM

from experiments.circular_v2.r25101 import formal_key as FK


def _nm(cid):
    return SM.brief(cid)["name"] if cid is not None else None


def step_view(pool, s):
    out = {"op": s.get("op"), "card": s.get("card"),
           "card_name": _nm(s.get("card")), "effect": s.get("effect")}
    for k in ("search", "discard", "targets", "materials"):
        if s.get(k) is not None:
            out[k] = list(s[k])
            out[k + "_names"] = [_nm(x) for x in s[k]]
    if s.get("target") is not None:
        out["target"] = s["target"]
        out["target_name"] = _nm(s["target"])
    for k in ("discard_slot", "material_slots", "or_op", "source_zone",
              "trigger_event", "material_zones"):
        if s.get(k) is not None:
            out[k] = s[k]
    if s.get("costs"):
        out["costs"] = [{"cid": c.get("cid"), "name": _nm(c.get("cid")),
                         "zone": c.get("zone"), "slot": c.get("slot"),
                         "kind": c.get("kind")}
                        for c in s["costs"]]
    return out


def narrate(pool, st):
    lines = []
    for i, s in enumerate(st.get("steps") or (), 1):
        v = step_view(pool, s)
        op = v["op"]
        if op in ("activate", "trigger"):
            t = f"{i}. {v['card_name']} 发动 {v['effect']}"
            if v.get("search"):
                t += "，检索 " + "、".join(v["search_names"])
            if v.get("discard"):
                ds = [n or "1张手卡(任意/待绑定)" for n in v["discard_names"]]
                t += "，丢弃 " + "、".join(ds)
            if v.get("materials"):
                t += "，融合召唤 %s（素材：%s）" % (
                    v.get("target_name"),
                    "、".join(n or "手卡/场上怪兽" for n in v["materials_names"]))
            if v.get("targets") and not v.get("materials"):
                t += "，选择 " + "、".join(v["targets_names"])
            lines.append(t)
        elif op == "normal_summon":
            lines.append(f"{i}. 通常召唤 {v['card_name']}")
        elif op.endswith("_summon"):
            lines.append(f"{i}. {op[:-7]}召唤 {v['target_name']}（素材：%s）" %
                         "、".join(n or "待绑定怪兽"
                                  for n in v.get("materials_names", [])))
        else:
            lines.append(f"{i}. {op} {v.get('card_name')}")
    return lines


def opening_requirements(pool, st):
    out = []
    for s in st["opening"]:
        out.append({
            "slot": s["id"], "card": s.get("cid"),
            "filter": s.get("filter") or {},
            "filter_desc": SM.describe_filter(s.get("filter") or {}),
            "role": s.get("role"), "reason": s.get("reason"),
            "spent": bool(s.get("spent")),
        })
    return out


def route_class(st):
    reqs = st["opening"]
    if len(reqs) <= 1:
        return "single"
    extra = reqs[1:]
    if all(not (r.get("filter") or {}) for r in extra):
        return "pseudo_1card_any"
    if len(reqs) == 2:
        return "2card_typed"
    return "%dcard_multi" % len(reqs)


def final_zones(st):
    return {z: {str(k): int(v) for k, v in st[z].items()}
            for z in ("hand", "field", "grave", "banished", "szone")}


def record_route(pool, st, target, experiment="", opts=None):
    views = [step_view(pool, s) for s in st.get("steps") or ()]
    opening = opening_requirements(pool, st)
    rid_raw = repr((int(target), [(v.get("op"), v.get("card"), v.get("effect"),
                                   tuple(v.get("search") or ()),
                                   tuple(v.get("discard") or ()),
                                   v.get("target"),
                                   tuple(v.get("materials") or ()))
                                  for v in views],
                    [(o.get("slot"), o.get("card"), str(o.get("filter")),
                      o.get("spent")) for o in opening]))
    rid = "r25101-" + hashlib.sha1(rid_raw.encode()).hexdigest()[:12]
    caps = FK.capabilities_formal(pool, st)
    return {
        "route_id": rid, "experiment": experiment,
        "target": int(target), "route_class": route_class(st),
        "opening_requirements": opening, "steps": views,
        "narration": narrate(pool, st),
        "final_zones": final_zones(st),
        "deck_req": {str(k): int(v) for k, v in st["deck_req"].items()},
        "deck_roles": {str(k): list(v) for k, v in st["deck_roles"].items()},
        "extra_req": {str(k): int(v) for k, v in st["extra_req"].items()},
        "extra_roles": {str(k): list(v) for k, v in st["extra_roles"].items()},
        "capabilities": caps,
        "resource_vector": FK.resource_vector(pool, st),
        "capability_predicates": FK.capability_predicates(pool, st),
        "depth": len(views), "normal_used": bool(st["normal_used"]),
        "locks": st.get("locks") or [],
        "external": st.get("external") or [],
        "notes": st.get("notes") or [],
        "reasons": st.get("reasons") or [],
        "trace": st.get("trace") or [],
        "snapshots": (st.get("flags") or {}).get("snapshots") or [],
        "goal_met": False, "status": FK.UNKNOWN,
        "search_opts": dict(opts or {}),
    }


def first_layer_entry(pool, st):
    steps = st.get("steps") or []
    last = steps[-1] if steps else {}
    return {
        "opening_size": len(st["opening"]),
        "search": list(last.get("search") or ()),
        "discard": list(last.get("discard") or ()),
        "opened_extra_slot": len(st["opening"]) > 1,
        "field": {str(k): int(v) for k, v in st["field"].items()},
        "hand": {str(k): int(v) for k, v in st["hand"].items()},
        "grave": {str(k): int(v) for k, v in st["grave"].items()},
        "pending": [(p.get("cid"), p.get("eid"), p.get("forced"))
                    for p in st.get("pending") or ()],
        "capability_predicates": FK.capability_predicates(pool, st),
        "resource_vector": FK.resource_vector(pool, st),
    }
