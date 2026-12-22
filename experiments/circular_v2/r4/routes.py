"""Known first-round routes as post-hoc validation (never fed to search)."""
import hashlib
import json
from pathlib import Path

from ..experiment_cases import ROUTE_CASES
from ..goaless_trace import replay_to_snapshot2
from ..scenarios import make_scenario
from ..solver import solve
from .coverage import visible_board_key


def route_signature_from_state(snap, events, self_player=0):
    acts = sorted({(e["code"], e["desc_code"], e["desc_index"])
                   for e in events
                   if e.get("kind") == "chain_activate"
                   and e.get("controller") == self_player})
    payload = {
        "board": visible_board_key(snap),
        "activated": acts,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True,
                                       ensure_ascii=True).encode()).hexdigest()
    return {"board": payload["board"], "activated": acts,
            "signature": digest, "prefix_len": None}


def build_known_routes(root, cache_path=None, solve_nodes=3000, timeout=30.0):
    cache_path = Path(cache_path) if cache_path else None
    if cache_path and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    routes = []
    for name, goal, opp in ROUTE_CASES:
        spec = make_scenario(name=name, opp=opp)
        sol = solve(spec, goal, max_nodes=solve_nodes, max_depth=180,
                    timeout=timeout, root=root)
        rec = {"name": name, "goal": goal, "opp_policy": opp,
               "status": sol["status"], "prefix": None,
               "signature": None, "board": None, "activated": []}
        if sol["solution"] is not None:
            prefix = sol["solution"]["prefix"]
            replay = replay_to_snapshot2(spec, prefix, root=root, mode="lua")
            sig = route_signature_from_state(replay["snapshot"], replay["events"])
            sig["prefix_len"] = len(prefix)
            rec.update(prefix=prefix, **sig)
        routes.append(rec)
    sigs = {}
    for rec in routes:
        if rec["signature"] and rec["signature"] not in sigs:
            sigs[rec["signature"]] = f"R{len(sigs) + 1}"
        rec["independent_id"] = sigs.get(rec["signature"])
    out = {"routes": routes,
           "independent_signatures": len(sigs),
           "note": "Generated post-hoc with goal-specific solver; not used by search."}
    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(out, ensure_ascii=False, indent=2),
                              encoding="utf-8")
    return out


def _terminal_sig(term, self_player=0):
    snap = term.get("snapshot")
    if snap is None:
        return None
    feats = term.get("features") or {}
    acts = sorted(tuple(x) for x in (feats.get("activated") or ()))
    payload = {"board": visible_board_key(snap), "activated": acts}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True,
                                       ensure_ascii=True).encode()).hexdigest()
    return digest


def evaluate_routes(terminals, routes, opp_policy, self_player=0):
    selected = [r for r in routes if r.get("opp_policy") == opp_policy]
    by_sig = {}
    for t in terminals:
        sig = _terminal_sig(t, self_player)
        if sig is None:
            continue
        at = t.get("time_sec")
        cur = by_sig.get(sig)
        if cur is None or (at is not None and (cur.get("time_sec") is None
                                               or at < cur["time_sec"])):
            by_sig[sig] = t
    target_hits, independent_hits = [], {}
    for r in selected:
        hit = by_sig.get(r.get("signature")) if r.get("signature") else None
        row = {"name": r["name"], "goal": r["goal"], "opp_policy": r["opp_policy"],
               "independent_id": r.get("independent_id"), "hit": hit is not None,
               "first_time_sec": None if hit is None else hit.get("time_sec"),
               "matched_prefix_len": None if hit is None else hit.get("prefix_len")}
        target_hits.append(row)
        if row["hit"] and r.get("independent_id"):
            key = r["independent_id"]
            if key not in independent_hits or (
                    row["first_time_sec"] is not None
                    and (independent_hits[key]["first_time_sec"] is None
                         or row["first_time_sec"] < independent_hits[key]["first_time_sec"])):
                independent_hits[key] = row
    independent_total = len({r.get("independent_id") for r in selected
                             if r.get("independent_id")})
    return {
        "opp_policy": opp_policy,
        "targets_total": len(selected),
        "targets_hit": sum(1 for r in target_hits if r["hit"]),
        "independent_total": independent_total,
        "independent_hit": len(independent_hits),
        "target_hits": target_hits,
        "independent_hit_names": sorted(independent_hits),
    }
