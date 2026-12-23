"""Plan finalization: resolve variables, schedule steps, explain in Chinese."""
from .common import card_name
from .naming import _name
from .explain import explain_zh


def _resolve(ref, b):
    if isinstance(ref, str):
        return b.resolve(ref)
    return ref


def resolve_steps(b):
    out = []
    for i, st in enumerate(b.steps):
        cid = _resolve(st.get("card"), b)
        cid = int(cid) if cid is not None else None
        tgt = []
        for t in st.get("target") or ():
            tc = _resolve(t, b)
            tc = int(tc) if tc is not None else None
            tgt.append({"card": tc, "name": _name(tc)})
        outs = []
        for o in st.get("outcomes") or ():
            o2 = {"op": o} if isinstance(o, str) else dict(o)
            if "card" in o2:
                o2["card"] = _resolve(o2["card"], b)
            outs.append(o2)
        out.append({
            "index": i, "sid": st.get("sid"), "turn": st.get("turn"),
            "op": st.get("op"), "card": cid,
            "name": card_name(cid) if cid is not None else None,
            "card_var": st.get("card_var"),
            "effect_id": st.get("effect_id"), "actor": st.get("actor"),
            "target": tgt, "chain": bool(st.get("chain")),
            "chain_pos": st.get("chain_pos"), "outcomes": outs,
            "prov": st.get("prov") or {}, "note": st.get("note", ""),
        })
    return out


def _initial_out(b):
    init = b.initial
    out = {
        "hand": [{"card": c, "name": _name(c)} for c in init["hand"]],
        "hand_ids": list(init["hand"]),
        "our_mzone": [dict(x, name=_name(x.get("card"))) for x in
                      init["our_mzone"]],
        "our_szone": [dict(x, name=_name(x.get("card"))) for x in
                      init["our_szone"]],
        "our_fzone": [dict(x, name=_name(x.get("card"))) for x in
                      init["our_fzone"]],
        "opp_mzone": [dict(x, name=_name(x.get("card"))) for x in
                      init["opp_mzone"]],
        "opp_szone": [dict(x, name=_name(x.get("card"))) for x in
                      init["opp_szone"]],
        "opp_hand_count": b.cfg.get("opp_hand", 5),
        "our_grave": [], "opp_grave": [],
    }
    return out


def finalize_plan(b, target_card, te_prof, cfg, stats):
    steps = resolve_steps(b)
    order = sorted(range(len(steps)),
                   key=lambda i: (steps[i]["turn"], i))
    schedule = [steps[i] for i in order]
    chain = []
    for i in b.chain:
        st = steps[i]
        chain.append({"card": st["card"], "effect_id": st["effect_id"],
                      "actor": st["actor"], "chain_pos": st["chain_pos"],
                      "sid": st["sid"], "op": st["op"]})
    variables = {}
    for var, cid in b.bindings.items():
        variables[var] = cid
    plan = {
        "target_card": int(target_card),
        "target_name": card_name(int(target_card)),
        "target_effect": te_prof["effect"],
        "group": cfg.get("group"),
        "satisfiable": True,
        "level": "L1_abstract_satisfiable",
        "initial": _initial_out(b),
        "givens": list(b.givens),
        "steps": steps,
        "schedule": schedule,
        "chain": chain,
        "variables": variables,
        "var_roles": dict(b.var_roles),
        "assumptions": list(b.assumptions),
        "unverified": list(b.unverified),
        "open_conditions": list(b.open_conditions),
        "notes": list(b.notes),
        "trace": list(b.trace),
        "provenance": list(b.provenance),
        "resource_estimate": {
            "hand_cards": len(b.initial["hand"]),
            "hand_ids": list(b.initial["hand"]),
            "givens": len(b.givens),
            "turns": max([s["turn"] for s in schedule] or [0]),
            "normal_summons": sum(1 for s in schedule
                                  if s["op"] == "summon"),
            "ns_by_turn": {str(k): v for k, v in b.ns_by_turn.items()},
        },
        "budget": stats,
        "cfg_key": {k: cfg.get(k) for k in (
            "max_hand", "max_turns", "allow_our_given", "allow_opp_given",
            "allow_opp_generic_monster", "allow_open",
            "allow_unverified", "opp_hand")},
    }
    plan["explanation_zh"] = explain_zh(plan)
    return plan
