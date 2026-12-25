"""Build tactics DB from R25.5 experiment results."""
from collections import Counter

from experiments.circular_v2.r255 import output as OUT, paths as P


def _tactic_parts(tac, plan):
    meta = tac.get("meta") or {}
    eng = tac.get("engine") or {}
    return {
        "cards": [int(c) for c in tac.get("cards") or ()],
        "names": [P.name(int(c)) for c in tac.get("cards") or ()],
        "level": tac.get("level"), "status": tac.get("status"),
        "engine_verified": bool(eng.get("checks_all")),
        "checks": eng.get("checks"), "hand_req": [int(h.get("cid"))
            for h in tac.get("H") or () if h.get("cid") is not None],
        "required_main": meta.get("required_main") or {},
        "required_extra": meta.get("required_extra") or {},
        "steps_zh": OUT.plan_lines(plan or {}),
        "summary_zh": OUT.tactic_zh(tac),
    }


def _entry(name, mode, plan, tac, pool=None, source=None, cf=None,
           cf_confirmed=None):
    if not tac:
        return None
    e = {"name": name, "mode": mode, "pool": pool, "source": source,
         "plan": plan, "tactic": tac, "counterfactual": cf}
    e.update(_tactic_parts(tac, plan))
    e["payoffs"] = [o.get("label") or o.get("op") for o in
                    (tac.get("O") or {}).get("outputs") or ()]
    e["opponent_dependence"] = tac.get("X") or []
    if cf:
        e["substitutable_components"] = cf.get("substitute_works") or []
    if cf_confirmed is None:
        cf_confirmed = bool(cf and cf.get("confirmed"))
    e["counterfactual_confirmed"] = bool(cf_confirmed)
    return e


def _c_dedup(c):
    seen, out = {}, []
    for i, r in enumerate(c.get("verified_tactics") or ()):
        tac = r.get("tactic")
        plan = r.get("plan")
        if not tac or not plan or not r.get("complete_tactic"):
            continue
        key = (tuple(sorted(int(x) for x in r.get("cards") or ())),
               tuple((s.get("op"), s.get("card"), s.get("effect"),
                      tuple(s.get("search") or ()),
                      tuple(s.get("targets") or ()))
                     for s in plan.get("steps") or ()),
               tuple(plan.get("payoffs") or ()))
        if key in seen:
            e = seen[key]
            if r.get("pool") not in (e.get("pools") or []):
                e.setdefault("pools", [e.get("pool")]).append(r.get("pool"))
            e["counterfactual_confirmed"] = e["counterfactual_confirmed"] or \
                bool(r.get("counterfactual_confirmed"))
            continue
        name = "C_pool%s_%d" % (r.get("pool"), i)
        e = _entry(name, "D_unguided_pool", plan, tac,
                   pool=r.get("pool"), source=r.get("source"),
                   cf=r.get("counterfactual"),
                   cf_confirmed=bool(r.get("counterfactual_confirmed")))
        e["pools"] = [r.get("pool")]
        seen[key] = e
        out.append(e)
    return out


def build_tactics_db(a, b, c, mode_a):
    db = []
    for i, v in enumerate((a or {}).get("a1", {}).get("verified") or ()):
        e = _entry("A1_foolish_%d" % i, "B_start_card", v.get("plan"),
                   v.get("tactic"), source="foolish_a1",
                   cf=v.get("counterfactual"), cf_confirmed=v.get("counterfactual", {}).get("confirmed") if isinstance(v.get("counterfactual"), dict) else None)
        if e:
            e["target_cards"] = v.get("cards")
            db.append(e)
    for i, v in enumerate((a or {}).get("a2", {}).get("foolish_verified") or ()):
        e = _entry("A2_unguided_foolish_%d" % i, "D_unguided_pool",
                   v.get("plan"), v.get("tactic"), source="foolish_a2",
                   cf=v.get("counterfactual"))
        if e:
            db.append(e)
    for i, v in enumerate(((b or {}).get("discovery") or {}).get("verified") or ()):
        e = _entry("B_firefighter_%d" % i, "B_start_card", v.get("plan"),
                   v.get("tactic"), source="firefighter_b",
                   cf=v.get("counterfactual"))
        if e:
            db.append(e)
    for i, m in enumerate((mode_a or {}).get("results") or ()):
        for j, t in enumerate(m.get("tactics") or ()):
            e = _entry("modeA_%s_%d" % (m.get("name"), j),
                       "A_known_replay", t.get("plan"), t.get("tactic"),
                       source="known_replay", cf=t.get("counterfactual"))
            if e:
                db.append(e)
    db.extend(_c_dedup(c))
    return {"schema": "r255_tactics_db_v1", "n_entries": len(db),
            "by_mode": dict(Counter(e["mode"] for e in db)),
            "entries": db}
