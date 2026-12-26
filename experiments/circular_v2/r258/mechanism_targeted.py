"""Targeted real-engine mechanism probes from cached offered branch seeds."""
from experiments.circular_v2.r258 import branch as BR
from experiments.circular_v2.r258 import cardinfo as CI
from experiments.circular_v2.r258 import counterfactual as CF
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import env_table as ET
from experiments.circular_v2.r258 import opp_samples as OS, routes as RT


def _seed_sample(env, cid, n=40):
    doc = ET.load_env_probe(env)
    det = ((doc.get("branch_detail") or {}).get(str(cid)) or {}).get(
        "samples") or []
    offered = [s for s in det if s.get("outcome")]
    if not offered:
        return None, None
    seed = int(offered[0]["seed"])
    samples = OS.natural_samples(env, n=n, seed0=50000)
    sm = next((s for s in samples if int(s["seed"]) == seed), None)
    return sm, offered[0]


def _run_card_branch(env, cid):
    sm, cached = _seed_sample(env, cid)
    if sm is None:
        return None
    spec = OS.spec_for(sm, [int(cid)] + [U.NORMAL_FILLER] * 4,
                       U.our_deck(include_rescue=cid == 38339996),
                       U.our_extra(env))
    route = RT.drive_route(spec, watch_cids=[cid], record_all_windows=True,
                           collect_actions=True)
    hits = [w for w in route["windows"] if w.get("watch_hit_labels")]
    if not hits:
        return None
    w = hits[0]
    b = BR.execute_branch(spec, route["actions"], w["prefix_len"],
                          card_cid=cid)
    if not b.get("ok"):
        return None
    cmp = CF.compare(route["final_state"], b, 0)
    return {"sample": sm, "window": w, "branch": b, "cmp": cmp,
            "route": route}


def _tokens_in_state(state, player=0):
    out = []
    pl = state["players"][str(player)]
    for e in pl["mzone"]:
        m = {}
        try:
            m = CI.meta(e["code"])
        except Exception:
            pass
        out.append({"code": e["code"], "token": e.get("token"),
                    "atk": m.get("atk"), "def": m.get("def"),
                    "level": m.get("level"), "attribute": m.get("attribute"),
                    "race": m.get("race"),
                    "name": m.get("name")})
    return out


def nibiru_case(env="yaosheng"):
    r = _run_card_branch(env, 27204311)
    if r is None:
        return {"env": env, "card": 27204311, "found": False}
    b, cmp = r["branch"], r["cmp"]
    pst, bst = cmp["pass_caps"], cmp["branch_caps"]
    before = _tokens_in_state({"players": {"0": {
        "mzone": [{"code": c} for c in pst["field_codes"]]}}}, 0)
    return {
        "env": env, "card": 27204311, "found": True,
        "seed": r["sample"]["seed"], "prompt": r["window"]["prompt"],
        "window_public_opp_field": r["window"]["public"]["opp_mzone"],
        "window_public_opp_szone": r["window"]["public"]["opp_szone"],
        "branch_summons": (b.get("events_summary") or {}).get("summons"),
        "opponent_before_field": pst["field_codes"],
        "opponent_after_mzone": _tokens_in_state(b["final_state"], 0),
        "opponent_mzone_after_tokens": [
            e for e in _tokens_in_state(b["final_state"], 0)
            if e.get("token")],
        "our_mzone_after": _tokens_in_state(b["final_state"], 1),
        "outcome": cmp["outcome"],
        "observed_lost": cmp["observed_lost"],
        "observed_gained": cmp["observed_gained"],
        "opponent_resources": cmp["opponent_resources"],
        "our_resources": cmp["our_resources"],
        "mechanism": cmp["mechanism"],
        "pass_field_preset": before,
    }


def lock_case(env="yaosheng"):
    r = _run_card_branch(env, 94145021)
    if r is None:
        return {"env": env, "card": 94145021, "found": False}
    b, cmp = r["branch"], r["cmp"]
    cons = b["final_state"].get("constraints") or {}
    return {
        "env": env, "card": 94145021, "found": True,
        "seed": r["sample"]["seed"], "prompt": r["window"]["prompt"],
        "outcome": cmp["outcome"], "same_endboard": cmp["same_endboard"],
        "observed_lost": cmp["observed_lost"],
        "observed_gained": cmp["observed_gained"],
        "opponent_resources": cmp["opponent_resources"],
        "mechanism": cmp["mechanism"],
        "final_constraints": cons,
        "legal_actions_probe_note": "final snapshot constraints/flags",
    }


def maxx_multi_summon_case():
    """Maxx C vs one effect that special summons four tokens at once."""
    from experiments.circular_v2.r5 import specs as SP
    opp_deck = {"main": [73915051] * 3 + [89631139] * 37,
                "extra": [], "side": []}
    sp = SP.make_spec([23434538] + [U.NORMAL_FILLER] * 4, U.our_deck(), [],
                      opp_deck=opp_deck, seed=999,
                      opp_hand=[73915051] + [89631139] * 4,
                      opp_seed=1234, first_player=1, name="maxx_multi")
    rt = RT.drive_route(sp, watch_cids=[23434538],
                        record_all_windows=True, collect_actions=True)
    hits = [w for w in rt["windows"] if w.get("watch_hit_labels")]
    if not hits:
        return {"found": False}
    w = hits[0]
    b = BR.execute_branch(sp, rt["actions"], w["prefix_len"],
                          card_cid=23434538)
    evs = b.get("events") or []
    seq = [{"kind": e.get("kind"), "code": e.get("code"),
            "player": e.get("player"), "codes": e.get("codes")}
           for e in evs if e.get("kind") in ("spsummoning", "summoning",
                                             "draw")]
    sps = [e for e in evs if e.get("kind") in ("spsummoning", "summoning")]
    draws = [e for e in evs if e.get("kind") == "draw"]
    return {
        "found": True, "seed": 999, "window_step": w["step"],
        "window_prompt": w["prompt"],
        "window_legal": w["legal_labels"],
        "window_chain": w["public"]["chain"],
        "special_summon_events": len(sps),
        "summon_codes": [e.get("code") for e in sps],
        "draw_events": len(draws),
        "draw_player_and_codes": [
            {"player": e.get("player"), "codes": e.get("codes")}
            for e in draws],
        "final_opp_mzone": [
            e["code"] for e in b["final_state"]["players"]["0"]["mzone"]],
        "our_hand_size_after": len(b["final_state"]["players"]["1"]["hand"]),
        "event_sequence": seq,
        "outcome": CF.compare(rt["final_state"], b, 0)["outcome"],
    }


def maxx_case(env="yaosheng"):
    r = _run_card_branch(env, 23434538)
    if r is None:
        return {"env": env, "card": 23434538, "found": False}
    b, cmp = r["branch"], r["cmp"]
    evs = b.get("events") or []
    seq = []
    cur = None
    for e in evs:
        k = e.get("kind")
        if k in ("spsummoning", "summoning"):
            cur = {"summon_kind": k, "summon_code": e.get("code"),
                   "controller": e.get("controller"),
                   "draws": [], "draw_codes": []}
            seq.append(cur)
        elif k == "draw" and cur is not None:
            codes = e.get("codes") or e.get("code") or []
            if isinstance(codes, int):
                codes = [codes]
            cur["draw_codes"].extend(codes)
            cur["draws"].append(1)
            if len(codes) > 1:
                cur["draws"][-1] = len(codes)
    ms = cmp["mechanism"]
    draws = b.get("events_summary", {}).get("draws") or []
    return {
        "env": env, "card": 23434538, "found": True,
        "seed": r["sample"]["seed"], "prompt": r["window"]["prompt"],
        "our_draw_count": ms["our_draw_count"],
        "our_draw_codes": ms["our_draw_codes"],
        "opponent_summon_events_in_branch": ms["opponent_summon_events"],
        "draws_per_event_sequence": seq,
        "draw_events_raw": draws,
        "our_hand_after": b["final_state"]["players"]["1"]["hand"],
        "mechanism": ms, "outcome": cmp["outcome"],
        "same_endboard": cmp["same_endboard"],
        "opponent_resources": cmp["opponent_resources"],
        "our_resources": cmp["our_resources"],
    }
