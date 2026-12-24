"""Microbenchmarks: init, digest, snapshot, action, checkpoint, depth, memory."""
import time
import tracemalloc

from ..r16 import decks
from ..r16.battle_scenarios import build_cases
from ..r16.duel import make_runner
from ..r16.policy import policy_greedy
from ..replay import make_entry
from ..r16.state_hash import state_digest
from ..r16.search_core import lite_entry
from ..r16.turns import prefix_to_turn
from .arena import ArenaRunner
from .backend import activate_core
from .optimizations import fast_state_digest
from .bench_util import ms, us, summary


def micro(corpus, sc):
    out = {}
    s3, p3 = sc["three_be"]["spec"], sc["three_be"]["prefix"]
    r = ArenaRunner(s3, corpus=corpus, extended=True, prefix=p3)
    activate_core(r.session.core)
    try:
        vals = []
        for _ in range(2000):
            t = time.perf_counter(); r.digest(); vals.append(time.perf_counter() - t)
        out["native_digest_us"] = {k: us(v) if isinstance(v, float) else v
                                   for k, v in summary(vals).items()}
        r.session._snap2_cache = None
        t = time.perf_counter(); snap = r.snapshot2()
        out["snapshot2_miss_first_us"] = us(time.perf_counter() - t)
        for label, fn, reps, scale in (
            ("snapshot2_miss", lambda: _snap_miss(r), 100, us),
            ("snapshot2_hit", lambda: r.snapshot2(), 2000, us),
            ("state_digest", lambda: state_digest(snap), 1000, us),
            ("fast_state_digest", lambda: fast_state_digest(snap), 2000, us),
        ):
            vals = []
            for _ in range(reps):
                t = time.perf_counter(); fn(); vals.append(time.perf_counter() - t)
            out[label + "_us"] = {k: scale(v) if isinstance(v, float) else v
                                  for k, v in summary(vals).items()}
        vals = []
        for _ in range(500):
            t = time.perf_counter(); cp = r.save(); r.restore(cp); r.pop(cp)
            vals.append(time.perf_counter() - t)
        out["save_restore_pop_us"] = {k: us(v) if isinstance(v, float) else v
                                       for k, v in summary(vals).items()}
        p = r.prompt(); legal, _ = r.legal(p)
        out["branch_legal_count"] = len(legal)
        if len(legal) >= 2:
            e0 = make_entry(legal[0], p); e0["player"] = p.get("player")
            vals = []
            for _ in range(100):
                cp = r.save()
                t = time.perf_counter()
                r.respond(legal[0]); r.restore(cp)
                r.respond(legal[1]); r.restore(cp); r.pop(cp)
                vals.append(time.perf_counter() - t)
            out["arena_branch_pair_ms"] = {k: ms(v) if isinstance(v, float) else v
                                           for k, v in summary(vals).items()}
            vals = []
            for _ in range(5):
                t = time.perf_counter()
                rr = make_runner(s3, corpus=corpus, extended=True,
                                 prefix=list(p3) + [e0])
                rr.close(); vals.append(time.perf_counter() - t)
            out["replay_branch_creation_ms"] = {
                k: ms(v) if isinstance(v, float) else v
                for k, v in summary(vals).items()}
        vals = []
        for _ in range(50):
            p = r.prompt(); legal, _ = r.legal(p)
            if not legal:
                break
            t = time.perf_counter(); r.respond(legal[0])
            vals.append(time.perf_counter() - t)
        out["respond_step_us"] = {k: us(v) if isinstance(v, float) else v
                                  for k, v in summary(vals).items()}
    finally:
        r.close()
    for label, fn in (
        ("fresh_original_v2", lambda: make_runner(s3, extended=True)),
        ("fresh_arena_v2", lambda: ArenaRunner(s3, extended=True)),
        ("shared_original_v2", lambda: make_runner(s3, corpus=corpus, extended=True)),
        ("shared_arena_v2", lambda: ArenaRunner(s3, corpus=corpus, extended=True)),
    ):
        vals = []
        for _ in range(3):
            t = time.perf_counter(); rr = fn(); vals.append(time.perf_counter() - t); rr.close()
        out[f"init_{label}_ms"] = {k: ms(v) if isinstance(v, float) else v
                                   for k, v in summary(vals).items()}
    try:
        from ..r7.route_replay import replay_route
        t = time.perf_counter(); rr = replay_route(corpus=corpus, write=False)
        out["r7_route_replay"] = {"elapsed_ms": ms(time.perf_counter() - t),
                                  "legal": rr.get("legal"),
                                  "steps": rr.get("steps_completed"),
                                  "records": rr.get("prompt_records")}
    except Exception as exc:
        out["r7_route_replay"] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def _snap_miss(r):
    r.session._snap2_cache = None
    return r.snapshot2()


def depth_matrix(corpus):
    cases = build_cases()
    spec = cases["two_full_turns_real_draw"]["spec"]
    r = make_runner(spec, corpus=corpus, extended=True)
    entries = []
    try:
        for _ in range(230):
            if not r.at_prompt():
                break
            p = r.prompt(); legal, _ = r.legal(p)
            if not legal:
                break
            ch = policy_greedy(r, p, legal) or legal[0]
            r.respond(ch)
            entries.append(lite_entry(r.actions[-1]))
    finally:
        r.close()
    out = {"rollout_prompts": len(entries), "depths": {}}
    for depth in (10, 30, 60, 100, 200):
        pre = entries[:depth]
        if len(pre) < depth:
            out["depths"][str(depth)] = {"skipped": "prefix shorter"}
            continue
        row = {}
        for label, fn in (
            ("replay_baseline", lambda: make_runner(spec, corpus=corpus,
                                                    extended=True, prefix=pre)),
            ("arena_baseline", lambda: ArenaRunner(spec, corpus=corpus,
                                                   extended=True, prefix=pre)),
        ):
            vals = []
            for _ in range(2):
                t = time.perf_counter(); rr = fn(); vals.append(time.perf_counter() - t); rr.close()
            row[label] = {k: ms(v) if isinstance(v, float) else v
                          for k, v in summary(vals).items()}
        out["depths"][str(depth)] = row
    spec40, _ = decks.build_initial_state(
        "experiments/circular_v2/r5_decks/原神.ydk",
        "experiments/circular_v2/r5_decks/耀圣.ydk", seed=7, self_player=1)
    adv = prefix_to_turn(spec40, player=1, corpus=corpus)
    out["multi_turn_prefix"] = {
        "status": adv.get("status"), "prefix_len": len(adv.get("prefix", [])),
        "prompts": adv.get("prompts"),
        "turn": adv.get("state", {}).get("turn_count"),
        "turn_player": adv.get("state", {}).get("turn_player")}
    return out


def memory_probe(corpus, sc):
    out = {}
    from .bench_search import search_once
    for label, name, budget, backend, algo in (
        ("three_be_arena_opt", "three_be", 200, "arena", "opt"),
        ("two_be_arena_opt", "two_be", 60, "arena", "opt"),
        ("two_be_arena_base", "two_be", 60, "arena", "baseline"),
    ):
        tracemalloc.start()
        r = search_once(corpus, sc, name, budget, backend, algo)
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        out[label] = {
            "status": r["status"],
            "expansions": r["search"]["decision_expansions"],
            "steps": r["search"]["engine_steps"],
            "elapsed_sec": r["search"]["elapsed_sec"],
            "tracemalloc_peak_mb": round(peak / 1048576.0, 3),
            "tracemalloc_cur_mb": round(cur / 1048576.0, 3)}
    spec = sc["real_40_zhanji"]["spec"]
    pre = sc["real_40_zhanji"]["prefix"]
    r = ArenaRunner(spec, corpus=corpus, extended=True, prefix=pre)
    try:
        out["arena_stats_real40_root"] = r.arena.stats()
        out["fallback_scripts_real40"] = sorted(r.session.fallback_scripts)
    finally:
        r.close()
    try:
        import psutil
        out["process_rss_mb"] = round(psutil.Process().memory_info().rss / 1048576.0, 2)
    except Exception:
        out["process_rss_mb"] = None
    return out
