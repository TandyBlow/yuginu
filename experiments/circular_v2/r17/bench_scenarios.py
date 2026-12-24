"""Quick B0-B3 scenario probes (empty, 9-card, R7 replay, R13 4-card)."""
import argparse
import json
import time
from pathlib import Path

from ..r16.battle_runner import policy_basic
from ..r16.duel import make_runner
from ..r16.policy import policy_greedy
from .arena import ArenaRunner
from .backend import activate_core, shared_corpus_instance
from .bench_util import build_scenarios, ms, summary, timed_ms
from .verify_backend import write_json

ROOT = Path(__file__).resolve().parents[3]


def _rollout(runner, max_prompts=80):
    steps = 0
    t = time.perf_counter()
    for _ in range(max_prompts):
        if not runner.at_prompt() or runner.win_info():
            break
        p = runner.prompt()
        legal, _ = runner.legal(p)
        if not legal:
            break
        ch = policy_greedy(runner, p, legal) or legal[0]
        runner.respond(ch)
        steps += 1
    return {"steps": steps, "elapsed_ms": ms(time.perf_counter() - t),
            "ms_per_step": ms((time.perf_counter() - t) / max(1, steps))}


def probe_scenario(corpus, sc, name, reps=3):
    entry = sc[name]
    out = {"prefix_len": len(entry["prefix"])}
    for label, cls, kw in (
        ("original", make_runner, {}),
        ("arena", ArenaRunner, {"stop_gc": True}),
    ):
        vals = []
        steps = 0
        for _ in range(reps):
            t = time.perf_counter()
            r = cls(entry["spec"], corpus=corpus, extended=True,
                    prefix=entry["prefix"], **kw)
            init = time.perf_counter() - t
            activate_core(r.session.core)
            if not r.at_prompt() or r.win_info():
                r.close()
                vals.append(init)
                continue
            try:
                roll = _rollout(r, 80)
                steps = roll["steps"]
            finally:
                r.close()
            vals.append(init)
        out[label] = {"init_ms": {k: ms(v) if isinstance(v, float) else v
                                  for k, v in summary(vals).items()},
                      "rollout_steps": steps}
    # rollout timing on arena (shared corpus)
    r = ArenaRunner(entry["spec"], corpus=corpus, extended=True,
                    prefix=entry["prefix"])
    try:
        out["arena_rollout"] = _rollout(r, 80)
    finally:
        r.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "experiments/circular_v2/r17_results/benchmark_scenarios.json"))
    args = ap.parse_args(argv)
    corpus = shared_corpus_instance()
    sc = build_scenarios(corpus)
    out = {"schema": "r17_scenario_probe_v1", "B0_empty": probe_scenario(corpus, sc, "empty"),
           "B1_nine_card": probe_scenario(corpus, sc, "nine_card"),
           "B3_wuzhi_r13": probe_scenario(corpus, sc, "wuzhi_r13")}
    from ..r7.route_replay import replay_route
    t = time.perf_counter()
    r7 = replay_route(corpus=corpus, write=False)
    out["B2_r7_route_replay"] = {"elapsed_ms": ms(time.perf_counter() - t),
                                 "legal": r7.get("legal"),
                                 "steps_completed": r7.get("steps_completed"),
                                 "prompt_records": r7.get("prompt_records")}
    write_json(Path(args.out), out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
