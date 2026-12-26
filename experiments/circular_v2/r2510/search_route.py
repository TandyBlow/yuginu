"""Route extraction, narration and relevance for forward search."""
import hashlib

from experiments.circular_v2.r251 import cards as C

from . import capabilities as CAP, semantics as SM, state as ST




def route_sig(st):
    return tuple(
        (s.get("op"), s.get("card"), s.get("effect"),
         tuple(s.get("search") or ()),
         tuple((x if x is not None else "slot")
               for x in (s.get("discard") or ())),
         s.get("target"), tuple(s.get("materials") or ()),
         tuple(s.get("targets") or ()))
        for s in st["steps"])


def _step_view(pool, s):
    def nm(c):
        return SM.brief(c)["name"] if c else None
    out = {"op": s.get("op"), "card": s.get("card"),
           "card_name": nm(s.get("card")), "effect": s.get("effect")}
    for k in ("search", "discard", "targets", "materials"):
        if s.get(k) is not None:
            out[k] = list(s[k])
            if k != "materials":
                out[k + "_names"] = [nm(x) for x in s[k]]
            else:
                out[k + "_names"] = [nm(x) for x in s[k]]
    if s.get("target") is not None:
        out["target"] = s["target"]
        out["target_name"] = nm(s["target"])
    for k in ("discard_slot", "material_slots", "or_op"):
        if s.get(k) is not None:
            out[k] = s[k]
    if s.get("costs"):
        out["costs"] = [{"cid": c.get("cid"), "name": nm(c.get("cid")),
                         "zone": c.get("zone"), "slot": c.get("slot")}
                        for c in s["costs"]]
    return out


def narrate(pool, st):
    lines = []
    for i, s in enumerate(st["steps"], 1):
        v = _step_view(pool, s)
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
            if v["effect"] in ("e2", "e3") and not v.get("materials") and \
                    v.get("targets") is None and v["card"] not in (v.get("target"),):
                pass
            lines.append(t)
        elif op == "normal_summon":
            lines.append(f"{i}. 通常召唤 {v['card_name']}")
        elif op.endswith("_summon"):
            lines.append(f"{i}. {op[:-7]}召唤 {v['target_name']}（素材：%s）" %
                         "、".join(n or "待绑定怪兽" for n in v.get("materials_names", [])))
        else:
            lines.append(f"{i}. {op} {v.get('card_name')}")
    return lines


def core_relevance(pool, st, target):
    tsc = set(C.setcodes(int(target)))
    cards = set(st["field"]) | set(st["extra_req"]) | set(st["hand"]) | \
        set(st["grave"]) | set(st["deck_req"])
    score = 0
    hits = []
    for cid in cards:
        if int(cid) == int(target) or (set(C.setcodes(int(cid))) & tsc):
            hits.append(int(cid))
            score += 2 if (cid in st["field"] or cid in st["extra_req"]) else 1
    return score, sorted(hits)

def route_record(pool, st, target, experiment="", extra=None):
    caps = CAP.capabilities(pool, st)
    y = CAP.route_yield(st, caps)
    reqs = CAP.opening_requirements(st)
    core_score, core_hits = core_relevance(pool, st, target)
    rec = {
        "experiment": experiment, "target": int(target),
        "opening_requirements": reqs,
        "route_class": CAP.route_class(st),
        "steps": [_step_view(pool, s) for s in st["steps"]],
        "narration": narrate(pool, st),
        "final_zones": {z: {str(k): int(v) for k, v in st[z].items()}
                        for z in ("hand", "field", "grave", "banished",
                                  "szone")},
        "symbolic": {z: st["symbolic"][z] for z in ST.ZONES},
        "deck_req": {str(k): int(v) for k, v in st["deck_req"].items()},
        "deck_roles": {str(k): v for k, v in st["deck_roles"].items()},
        "extra_req": {str(k): int(v) for k, v in st["extra_req"].items()},
        "extra_roles": {str(k): v for k, v in st["extra_roles"].items()},
        "capabilities": caps, "yield": y,
        "score": CAP.state_score(pool, st), "depth": len(st["steps"]),
        "normal_used": bool(st["normal_used"]), "locks": st["locks"],
        "reasons": st["reasons"], "notes": st["notes"],
        "external": st["external"],
        "core_relevance": core_score, "core_hits": core_hits,
        "snapshots": st["flags"].get("snapshots") or [],
        "flags": {k: v for k, v in st["flags"].items()
                  if k not in ("fired_triggers", "snapshots")},
        "trace": st["trace"],
    }
    if extra:
        rec.update(extra)
    blob = str((route_sig(st), st["opening"]))
    rec["route_id"] = "r2510-" + hashlib.sha1(blob.encode()).hexdigest()[:12]
    return rec
