"""Real-engine replay traces for representative handtrap branch cases."""
import json

from experiments.circular_v2.r258 import branch as BR
from experiments.circular_v2.r258 import cardinfo as CI
from experiments.circular_v2.r258 import counterfactual as CF
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import env_table as ET
from experiments.circular_v2.r258 import opp_samples as OS, paths as P
from experiments.circular_v2.r258 import routes as RT

REPLAY_CARDS = (14558127, 23434538, 27204311, 38339996, 24508238,
                73642296, 59438930, 10045474)


def _seed_from_probe(env, cid, n=40):
    doc = ET.load_env_probe(env)
    det = ((doc.get("branch_detail") or {}).get(str(cid)) or {}).get(
        "samples") or []
    offered = [s for s in det if s.get("outcome") or s.get("chosen")]
    if not offered:
        return None
    seed = int(offered[0]["seed"])
    samples = OS.natural_samples(env, n=n, seed0=50000)
    return next((s for s in samples if int(s["seed"]) == seed), None)


def _trace(env, cid, n=40):
    sm = _seed_from_probe(env, cid, n=n)
    if sm is None:
        return {"env": env, "cid": cid, "found": False}
    spec = OS.spec_for(sm, [int(cid)] + [U.NORMAL_FILLER] * 4,
                       U.our_deck(include_rescue=cid == 38339996),
                       U.our_extra(env))
    route = RT.drive_route(spec, watch_cids=[cid], record_all_windows=True,
                           collect_actions=True)
    hits = [w for w in route["windows"] if w.get("watch_hit_labels")]
    if not hits:
        return {"env": env, "cid": cid, "found": False,
                "reason": "no_window", "seed": sm["seed"]}
    w = hits[0]
    b = BR.execute_branch(spec, route["actions"], w["prefix_len"],
                          card_cid=cid)
    if not b.get("ok"):
        return {"env": env, "cid": cid, "found": False,
                "reason": b.get("reason"), "seed": sm["seed"]}
    cmp = CF.compare(route["final_state"], b, 0)
    evs = b.get("events_summary") or {}
    return {
        "env": env, "cid": cid, "name": CI.name(cid), "found": True,
        "seed": sm["seed"], "our_hand": list(spec.get("hand") or ()),
        "opponent_hand": list(spec.get("opp_hand") or ()),
        "route_steps": route["steps"],
        "route_truncated": route["truncated"],
        "route_actions": route["actions"],
        "window": {
            "step": w["step"], "prompt": w["prompt"],
            "prefix_len": w["prefix_len"],
            "legal_labels": w["legal_labels"],
            "watch_hit_labels": w["watch_hit_labels"],
            "public": w["public"], "context": w["context"],
        },
        "branch": {
            "chosen": b.get("chosen"), "steps": b["steps"],
            "fixed_route_status": b["fixed_route_status"],
            "replan_status": b["replan_status"],
            "event_counts": evs.get("counts"),
            "links": evs.get("links"),
            "draws": evs.get("draws"),
            "summons": evs.get("summons"),
            "negations": evs.get("negations"),
        },
        "final_state_brief": {
            "opp_mzone": [e["code"] for e in
                          b["final_state"]["players"]["0"]["mzone"]],
            "opp_szone": [e["code"] for e in
                          b["final_state"]["players"]["0"]["szone"]],
            "opp_grave": [e["code"] for e in
                          b["final_state"]["players"]["0"]["grave"]],
            "our_hand": [e["code"] for e in
                         b["final_state"]["players"]["1"]["hand"]],
            "our_mzone": [e["code"] for e in
                          b["final_state"]["players"]["1"]["mzone"]],
            "lp": [b["final_state"]["players"]["0"]["lp"],
                   b["final_state"]["players"]["1"]["lp"]],
        },
        "outcome": cmp["outcome"],
        "same_endboard": cmp["same_endboard"],
        "observed_lost": cmp["observed_lost"],
        "observed_gained": cmp["observed_gained"],
        "mechanism": cmp["mechanism"],
    }


def run_all(envs=("yaosheng", "zhanji")):
    out = {"schema": "r258_replays_v1", "cases": {}}
    for env in envs:
        for cid in REPLAY_CARDS:
            out["cases"]["%s_%d" % (env, cid)] = _trace(env, cid)
    P.write_json(P.OUT / "replays.json", out)
    return out


if __name__ == "__main__":
    doc = run_all()
    print(json.dumps({k: (v.get("found"), v.get("outcome"))
                      for k, v in doc["cases"].items()}, ensure_ascii=False))
