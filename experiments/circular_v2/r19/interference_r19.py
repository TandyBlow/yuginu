"""Real legal interference probe: opponent hand trap vs winning route."""
import argparse
import copy
import json
import time

from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r18 import testset as T
from ..r18.search_runner import run_search
from . import fairness as F
from . import paths
from . import validate_r18_core as C

ASH = 14558127


def _ash_choice(legal):
    for c in legal:
        lab = c.get("label") or ""
        if lab.startswith("chain:") and f"c{ASH}:" in lab:
            return c
    return None


def probe_route(spec, route, viewer=1, corpus=None, budget=400,
                time_limit=5.0):
    corpus = corpus or shared_corpus_instance()
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=(), stop_gc=True)
    prefix = []
    ash_steps = []
    divergence = None
    replan = None
    route_ok = False
    t0 = time.perf_counter()
    try:
        for idx, ent in enumerate(route):
            if r.win_info():
                route_ok = r.win_info().get("winner") == viewer
                break
            if r.ev["kind"] != "prompt":
                divergence = {"at": idx, "reason": "not_prompt"}
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                divergence = {"at": idx, "reason": "blocked_or_no_legal"}
                break
            if p.get("player") != viewer:
                ash = _ash_choice(legal)
                if ash is not None:
                    ch = ash
                    ash_steps.append({"step": idx, "prompt": p["name"],
                                      "label": ch["label"]})
                else:
                    ch = F._match_choice(legal, ent.get("label"))
                    if ch is None:
                        ch = policy_decline(r, p, legal)
                    if ch is None:
                        divergence = {"at": idx, "reason": "opp_stuck"}
                        break
            else:
                ch = F._match_choice(legal, ent.get("label"))
                if ch is None:
                    divergence = {"at": idx,
                                  "reason": f"no match for {ent.get('label')}",
                                  "legal": [c["label"] for c in legal][:6]}
                    break
            entry, retry = _do(r, ch, p)
            if retry:
                divergence = {"at": idx, "reason": "retry"}
                break
            prefix.append(entry)
        if r.win_info():
            route_ok = r.win_info().get("winner") == viewer
        if not route_ok:
            rec = run_search(spec, prefix=prefix, player=viewer, algo="H1",
                             budget=budget, time_limit=time_limit,
                             information_mode="public_info", verify=True,
                             corpus=corpus)
            rep = rec.get("independent_replay") or {}
            replan = {
                "status": rec.get("status"), "found": bool(rec.get("found")),
                "replay_ok": bool(rep.get("ok")),
                "win": bool(rec.get("found") and rep.get("ok") and
                            (rep.get("win") or {}).get("status") == "WIN_SELF"),
                "route_len": len(rec.get("route") or []),
                "elapsed_sec": (rec.get("stats") or {}).get("elapsed_sec"),
                "budget_exhausted": (rec.get("conditions") or {}).get(
                    "budget_exhausted")}
        return {
            "route_ok_after_interference": bool(route_ok),
            "ash_activations": ash_steps,
            "divergence": divergence,
            "replan": replan,
            "elapsed_sec": round(time.perf_counter() - t0, 2)}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}",
                "ash_activations": ash_steps, "divergence": divergence,
                "elapsed_sec": round(time.perf_counter() - t0, 2)}
    finally:
        r.close()


def run_experiment(case_id="D1_A_zhanji_vs_yaosheng_seed7"):
    cases = {c["case_id"]: c for c in C.load_cases()}
    case = cases[case_id]
    spec, meta, _prefix = C.prepare(case, shared_corpus_instance())
    route = T.load_answers()["answers"][case_id]["route"]
    corpus = shared_corpus_instance()
    base = probe_route(spec, route, budget=400, time_limit=5.0,
                       corpus=corpus)
    rows = []
    for budget, tl in ((120, 3.0), (400, 5.0), (1200, 10.0)):
        res = probe_route(spec, route, budget=budget, time_limit=tl,
                          corpus=corpus)
        rows.append({"budget": budget, "time_limit": tl, **res})
    # Pareto frontier over compute budget: win vs replan time
    pareto = []
    for row in rows:
        rp = row.get("replan") or {}
        pareto.append({
            "budget": row["budget"],
            "win_after_ash": bool(rp.get("win")),
            "status": rp.get("status"),
            "replan_sec": rp.get("elapsed_sec"),
            "fixed_route_win": row["route_ok_after_interference"]})
    return {
        "case_id": case_id,
        "interference_card": ASH,
        "interference_policy": "opponent activates Ash Blossom at first legal chain",
        "no_interference": {
            "route_ok": True,
            "note": "R18 answer route is verified under opponent decline"},
        "base_probe": base,
        "budget_rows": rows, "pareto": pareto,
        "opponent_opening_has_ash": ASH in list(
            meta.get("expected_opp_opening") or []) or None}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--case", default="D1_A_zhanji_vs_yaosheng_seed7")
    a = p.parse_args(argv)
    out = run_experiment(a.case)
    paths.write_json(paths.OUT / "interference.json", out)
    print(json.dumps({
        "case": out["case_id"],
        "base": {k: out["base_probe"].get(k) for k in (
            "route_ok_after_interference", "ash_activations", "divergence")},
        "pareto": out["pareto"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
