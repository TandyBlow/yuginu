"""Resource provenance graph for one solver record."""
from experiments.circular_v2.r23 import identity as ID


def _name(cid):
    return ID.name(cid) if cid and int(cid) > 0 else None


def _step_io(st):
    d = st.get("diff") or {}
    act = st.get("action") or {}
    consumes, produces = [], []
    for m in d.get("moved") or ():
        item = {"uid": m.get("uid"), "cid": m.get("cid"),
                "name": _name(m.get("cid")),
                "from": m.get("from"), "to": m.get("to"),
                "prov": m.get("prov")}
        if m.get("from") in ("hand", "mzone", "emz", "szone", "fzone") and \
                m.get("to") in ("grave", "removed", "deck"):
            consumes.append(item)
        else:
            produces.append(item)
    for n in d.get("new") or ():
        if n.get("token") or int(n.get("cid") or 0) <= 0:
            continue
        produces.append({"uid": n.get("uid"), "cid": n.get("cid"),
                         "name": _name(n.get("cid")),
                         "from": n.get("prov"), "to": n.get("to"),
                         "prov": n.get("prov")})
    for c, delta in (d.get("deck_delta") or {}).items():
        if delta < 0:
            consumes.append({"cid": int(c), "name": _name(c),
                             "from": "deck", "to": "hand/field",
                             "prov": "deck_target", "n": -delta})
    for c, delta in (d.get("extra_delta") or {}).items():
        if delta < 0:
            consumes.append({"cid": int(c), "name": _name(c),
                             "from": "extra", "to": "field",
                             "prov": "extra_copy", "n": -delta})
    return {"action": act, "consumes": consumes, "produces": produces,
            "events": st.get("events") or [], "locks_added": d.get("locks_added") or ()}


def build_graph(record):
    """Nodes = entities; edges = action steps producing/consuming entities."""
    steps = []
    entities = {}
    for i, st in enumerate(record.get("trace") or ()):
        io = _step_io(st)
        io["i"] = i
        steps.append(io)
        for side in ("consumes", "produces"):
            for item in io[side]:
                uid = item.get("uid")
                key = str(uid) if uid is not None else "cid:%s" % item.get("cid")
                ent = entities.setdefault(key, {
                    "key": key, "uid": uid, "cid": item.get("cid"),
                    "name": item.get("name"),
                    "produced_by": [], "consumed_by": [],
                    "zone_trail": [], "alternative_sources": [],
                })
                if side == "produces":
                    ent["produced_by"].append(i)
                else:
                    ent["consumed_by"].append(i)
                ent["zone_trail"].append({
                    "step": i, "from": item.get("from"),
                    "to": item.get("to"), "prov": item.get("prov")})
    resources = []
    for key, ent in entities.items():
        produced = ent["produced_by"]
        consumed = ent["consumed_by"]
        resources.append({
            "resource": key, "cid": ent["cid"], "name": ent["name"],
            "produced_at": produced[0] if produced else None,
            "consumed_at": consumed[0] if consumed else None,
            "consumed": bool(consumed),
            "zone_trail": ent["zone_trail"],
            "alternative_sources": ent["alternative_sources"],
        })
    return {"steps": steps, "entities": entities, "resources": resources}


def alternative_sources(records, limit=200):
    """Map cid -> distinct (type, cid, eid) producers across records."""
    out = {}
    for rec in records[:limit]:
        for st in rec.get("trace") or ():
            act = st.get("action") or {}
            for n in (st.get("diff") or {}).get("new") or ():
                c = int(n.get("cid") or 0)
                if c <= 0 or n.get("token"):
                    continue
                key = (act.get("type"), act.get("cid"), act.get("eid"))
                out.setdefault(str(c), {"cid": c, "name": _name(c),
                                        "producers": []})
                if key not in out[str(c)]["producers"]:
                    out[str(c)]["producers"].append(list(key))
    return out


def attach_alternatives(graph, records):
    alts = alternative_sources(records)
    for r in graph["resources"]:
        a = alts.get(str(r["cid"]))
        if a:
            r["alternative_sources"] = a["producers"]
    return graph
