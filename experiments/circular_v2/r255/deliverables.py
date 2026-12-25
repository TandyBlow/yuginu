"""Build R25.5 tactics, incremental, joint, compression and replay deliverables."""
from collections import Counter

from experiments.circular_v2.r255 import compression as CMP
from experiments.circular_v2.r255 import incremental as INC, output as OUT
from experiments.circular_v2.r255 import paths as P, probability as PRB
from experiments.circular_v2.r255 import joint as JN


from .deliverables_db import build_tactics_db


def _prob_after(host, req_main, req_extra, hand_req):
    inc = INC.incremental(host, req_main, req_extra)
    rm = INC.add_remove_plan(host, req_main, req_extra)
    remove = {str(x["cid"]): int(x["count"])
              for x in rm.get("suggested_remove") or ()}
    res = INC.mutate_host(host, add_main=inc["added_main"],
                          remove_main=remove, add_extra=inc["added_extra"])
    if not res.get("ok"):
        res = INC.mutate_host(host, add_main=inc["added_main"],
                              add_extra=inc["added_extra"])
    deck = res["deck"]
    prob = PRB.prob_tactic(Counter(deck["main"]), req_main, hand_req,
                           req_extra, Counter(deck["extra"]))
    return prob, res, rm


def incremental_suite(db, host):
    rows = []
    for e in db.get("entries") or ():
        req_main, req_extra = e["required_main"], e["required_extra"]
        if not req_main and not req_extra:
            continue
        inc = INC.incremental(host, req_main, req_extra)
        prob, res, rm = _prob_after(host, req_main, req_extra,
                                    e.get("hand_req") or [])
        rows.append({
            "name": e["name"], "mode": e["mode"], "pool": e.get("pool"),
            "pools": e.get("pools"), "source": e.get("source"),
            "cards": e["cards"], "names": e["names"],
            "required_main": req_main, "required_extra": req_extra,
            "incremental": inc, "remove_plan": rm,
            "start_probability_after_swap": prob["probability"],
            "host_validation_after": res.get("ok"),
            "added": res.get("added"), "removed": res.get("removed")})
    return {"schema": "r255_incremental_v1", "host": "vs.ydk",
            "rows": rows}


def _pick(db, pred):
    for e in db.get("entries") or ():
        if pred(e):
            return e
    return None


def joint_suite(db, host):
    c = lambda cs: _pick(db, lambda e: sorted(e["cards"]) == sorted(cs))
    picks = {
        "B_chain": _pick(db, lambda e: 38339996 in e["cards"] and
                         64612053 in e["cards"]),
        "B_ff": _pick(db, lambda e: sorted(e["cards"]) == [38339996, 37495766]),
        "C_lanka": c([82738277, 28201945]),
        "C_clock": c([56308388, 10877309]),
        "A_foolish_sabala": _pick(db, lambda e: e["mode"] == "B_start_card"
                                  and 81439173 in e["cards"] and
                                  41165831 in e["cards"]),
        "C_ff_turb": c([37617348, 37495766, 38339996]),
        "C_one": _pick(db, lambda e: e["mode"] == "D_unguided_pool" and
                       2295440 in e["cards"] and 70703416 in e["cards"]),
        "C_tear": c([572850, 36577931]),
    }
    names = [k for k, v in picks.items() if v]
    rows = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = picks[names[i]], picks[names[j]]
            r = JN.joint_analysis(host, a["tactic"], b["tactic"])
            r.update({"a": names[i], "b": names[j], "a_name": a["name"],
                      "b_name": b["name"]})
            rows.append(r)
    self_rows = []
    for k in names[:2]:
        t = picks[k]["tactic"]
        r = JN.joint_analysis(host, t, t)
        r.update({"a": k, "b": k + "_same_tactic", "self_conflict": True})
        self_rows.append(r)
    return {"schema": "r255_joint_v1", "selected": {k: picks[k]["name"]
                                                     for k in names},
            "pairs": rows, "self_conflicts": self_rows}


def compression_suite(db, host):
    picks = [
        _pick(db, lambda e: e["mode"] == "B_start_card" and 81439173 in e["cards"]),
        _pick(db, lambda e: 38339996 in e["cards"] and 64612053 in e["cards"]),
        _pick(db, lambda e: sorted(e["cards"]) == sorted([82738277, 28201945])),
        _pick(db, lambda e: sorted(e["cards"]) == sorted([56308388, 10877309])),
    ]
    out = []
    for e in picks:
        if not e:
            continue
        v = {"ok": True, "level": e["level"], "status": e["status"],
             "plan": e["plan"], "tactic": e["tactic"]}
        try:
            r = CMP.compress(v, host=host,
                             opts={"max_states": 40, "max_plans": 2})
        except Exception as exc:
            r = {"error": type(exc).__name__ + ":" + str(exc)}
        out.append({"name": e["name"], "cards": e["cards"], "result": r})
    return {"schema": "r255_compression_v1", "rows": out}


def engine_replays(db):
    wanted = []
    for e in db.get("entries") or ():
        if e["name"].startswith(("A1_foolish_0", "A2_", "B_firefighter_0",
                                 "modeA_")):
            wanted.append(e)
        elif e["name"].startswith("C_") and len(wanted) < 12:
            wanted.append(e)
        if len(wanted) >= 12:
            break
    return {"schema": "r255_engine_replays_v1", "replays": [
        {"name": e["name"], "cards": e["cards"], "names": e["names"],
         "tactic_id": (e["tactic"] or {}).get("id"),
         "level": e["level"], "status": e["status"],
         "plan": e["plan"], "engine": (e["tactic"] or {}).get("engine"),
         "counterfactual": e.get("counterfactual")} for e in wanted]}
