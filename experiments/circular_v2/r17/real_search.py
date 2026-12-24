"""Real 40-card automatic expansion search from legal openings."""
import json
import shutil
import time
from pathlib import Path

from ..replay import entry_to_choice, prompt_hash
from ..r16 import decks
from ..r16.duel import make_runner
from ..r16.format import route_zh
from ..r16.lethal import search_spec
from ..r16.state_hash import summary2
from ..r16.turns import prefix_to_turn
from ..r16.verify_route import verify_route
from .backend import shared_corpus_instance
from .verify_backend import write_json

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "experiments/circular_v2/r17_results/real_search"
D = "experiments/circular_v2/"
GROUPS = {
    "A_zhanji_vs_yaosheng": (D + "r5_decks/原神.ydk",
                             D + "r5_decks/耀圣.ydk"),
    "B_yaosheng_vs_zhanji": (D + "r5_decks/耀圣.ydk",
                             D + "r5_decks/原神.ydk"),
    "C_r10_vs_zhanji": (D + "r10_results/reoptimize/original.ydk",
                        D + "r5_decks/原神.ydk"),
    "D_r11_vs_yaosheng": (D + "r11_results/decks/yaosheng_r11_candidate.ydk",
                          D + "r5_decks/耀圣.ydk"),
    "E_r10_vs_r11": (D + "r10_results/reoptimize/original.ydk",
                     D + "r11_results/decks/yaosheng_r11_candidate.ydk"),
}
TRACE_KINDS = ("attack", "battle", "damage", "recover", "pay_lp", "win",
               "draw", "summoning", "spsummoning", "move", "new_phase",
               "new_turn", "lpupdate", "chain")


def trace_route(spec, route, player, corpus):
    r = make_runner(spec, corpus=corpus, extended=True)
    steps, log = [], []
    prev_ev = 0
    try:
        for idx, ent in enumerate(route):
            if not r.at_prompt():
                steps.append({"index": idx, "error": "ended_before_step"})
                break
            p = r.prompt()
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                steps.append({"index": idx, "error": "prompt_divergence"})
                break
            before = {"state": dict(r.state), "snapshot": summary2(r.snapshot2())}
            r._respond_raw(entry_to_choice(ent))
            ev = r.session.events[prev_ev:]
            prev_ev = len(r.session.events)
            after = {"state": dict(r.state),
                     "snapshot": summary2(r.snapshot2()) if r.at_prompt() or r.win_info() else None}
            fev = [e for e in ev if e.get("kind") in TRACE_KINDS]
            steps.append({"index": idx, "prompt": p["name"], "label": ent.get("label"),
                          "before": before, "after": after, "events": fev})
            st = after["state"]
            log.append(f"{idx + 1}. {p['name']} {ent.get('label')} -> "
                       f"turn={st.get('turn_count')} phase={st.get('phase')} "
                       f"lp={st.get('lp')}")
        win = r.win_info()
    finally:
        r.close()
    return {"steps": steps, "log_zh": log, "win_event": win}


def _opening(spec):
    try:
        return decks.opening_hands(spec)
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def run_one(group, self_deck, opp_deck, seed, budget, corpus, out_dir):
    out_dir = Path(out_dir)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    t0 = time.perf_counter()
    spec, meta = decks.build_initial_state(self_deck, opp_deck, seed=seed,
                                           self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    rec = {
        "group": group, "seed": seed, "self_player": 1,
        "self_deck": self_deck, "opp_deck": opp_deck,
        "meta": meta, "prefix_status": adv.get("status"),
        "prefix_len": len(adv.get("prefix", [])),
        "prefix_state": adv.get("state"),
        "opening_hands": _opening(spec),
        "legal_notes": "second player; opponent turn passed with decline responses; "
                       "search uses public_info (no hidden hand/deck information)",
    }
    if adv.get("status") != "OK":
        rec["status"] = "PREFIX_" + str(adv.get("status"))
        rec["elapsed_sec"] = round(time.perf_counter() - t0, 3)
        return rec
    res = search_spec(spec, prefix=adv.get("prefix", []), player=1,
                      search_budget=budget, backend="arena", algo="opt",
                      corpus=corpus, information_mode="public_info",
                      max_prompts=800, max_depth=400)
    rec["search"] = {"status": res["status"],
                     "search": res["search"],
                     "conditions": res.get("conditions"),
                     "error": (res.get("conditions") or {}).get("error")}
    if res["status"] == "RAW_FOUND":
        route = res["route"]
        check = verify_route(spec, route, 1, corpus=None)
        rec["independent_replay"] = check
        rec["route"] = route
        rec["route_zh"] = route_zh(route, 1)
        trace = trace_route(spec, route, 1, corpus)
        rec["trace"] = trace
        rec["win_event"] = check.get("win")
        rec["status"] = "FOUND_LETHAL" if check.get("ok") else "REPLAY_MISMATCH"
    else:
        rec["status"] = res["status"]
        cond = res.get("conditions") or {}
        rec["why"] = {
            "budget_exhausted": cond.get("budget_exhausted"),
            "time_exhausted": cond.get("time_exhausted"),
            "limit_hit": cond.get("limit_hit"),
            "unsupported": cond.get("unsupported"),
            "error": cond.get("error"),
            "fail_reason_sample": cond.get("fail_reason_sample"),
            "completeness_basis": cond.get("completeness_basis"),
            "explanation": "not proven no-lethal unless exhaustive=True; "
                           "budget/unsupported/limit leave outcome unknown",
        }
    # save deck copies
    dd = Path(out_dir) / "decks"
    dd.mkdir(parents=True, exist_ok=True)
    copied = []
    for p in (self_deck, opp_deck):
        src = ROOT / p if not Path(p).is_absolute() else Path(p)
        if src.exists():
            dst = dd / src.name
            if not dst.exists():
                shutil.copyfile(src, dst)
            copied.append({"source": p, "copy": str(dst.resolve().relative_to(ROOT))})
    rec["deck_files"] = copied
    rec["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    return rec


def run_real_search(corpus=None, budget=400, seeds=(1, 7), out_dir=None,
                    groups=None):
    corpus = corpus or shared_corpus_instance()
    out_dir = Path(out_dir or OUT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    groups = groups or list(GROUPS)
    records, summary = [], []
    for group in groups:
        self_deck, opp_deck = GROUPS[group]
        for seed in seeds:
            rec = run_one(group, self_deck, opp_deck, seed, budget, corpus,
                          out_dir)
            records.append(rec)
            summary.append({"group": group, "seed": seed, "status": rec["status"],
                            "expansions": ((rec.get("search") or {}).get("search") or {}).get("decision_expansions"),
                            "steps": ((rec.get("search") or {}).get("search") or {}).get("engine_steps"),
                            "elapsed_sec": rec["elapsed_sec"],
                            "route_len": len(rec.get("route") or [])})
            print(f"[real] {group} seed={seed} {rec['status']} "
                  f"exp={summary[-1]['expansions']} t={rec['elapsed_sec']}s")
    out = {"schema": "r17_real_search_v1",
           "config": {"budget": budget, "seeds": list(seeds),
                      "backend": "arena", "algo": "opt",
                      "information_mode": "public_info",
                      "self_player": 1, "groups": list(GROUPS)},
           "summary": summary, "records": records}
    write_json(out_dir / "summary.json", out)
    for rec in records:
        write_json(out_dir / f"{rec['group']}_seed{rec['seed']}.json", rec)
    return out
