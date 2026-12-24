"""Performance measurements for R16 real-engine components."""
import json
import os
import time

from . import decks, deck_ops
from .battle_cases import make_spec, card
from .battle_scenarios import BE, turn2
from .duel import make_runner
from .lethal import find_lethal
from .perf_util import _mp_bench, _time, measure_extra
from .state_hash import state_digest
from ..native_duel import DuelSession


def measure_components():
    out = {}
    spec = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    prefix = turn2(spec)
    base = {"spec": spec, "prefix": prefix}

    def init_runner():
        r = make_runner(spec, extended=True)
        r.close()
    out["runner_init_v2_sec"], _ = _time(init_runner, 5)

    def init_lua():
        r = make_runner(spec, extended=True, mode="lua")
        r.close()
    out["runner_init_lua_sec"], _ = _time(init_lua, 3)

    t0 = time.perf_counter()
    s2 = DuelSession(spec, mode="v2", extended=True)
    out["core_init_lua_load_v2_sec"] = round(time.perf_counter() - t0, 6)
    s2.close()
    t0 = time.perf_counter()
    sl = DuelSession(spec, mode="lua", extended=True)
    out["core_init_lua_load_original_sec"] = round(
        time.perf_counter() - t0, 6)
    sl.close()

    def initial_state():
        decks.build_initial_state(
            deck_ops.find_key("原神.ydk"), deck_ops.find_key("耀圣.ydk"),
            seed=7)
    out["initial_state_build_sec"], _ = _time(initial_state, 5)

    def prefix_replay():
        r = make_runner(spec, extended=True, prefix=prefix)
        out["_last_runner_init"] = r.init_sec
        out["_last_replay"] = r.replay_sec
        r.close()
    prefix_replay()
    out["prefix_replay_2_entries_sec"] = round(out.pop("_last_replay"), 6)
    out["runner_init_with_prefix_sec"] = round(
        out.pop("_last_runner_init"), 6)

    r = make_runner(spec, extended=True, prefix=prefix)
    responses, legal_times, snapshot_cached, snap_hash = [], [], [], []
    n_steps = 60
    t_resp = 0.0
    for _ in range(n_steps):
        if r.win_info() or not r.at_prompt():
            break
        p = r.prompt()
        t0 = time.perf_counter()
        legal, _meta = r.legal(p)
        legal_times.append(time.perf_counter() - t0)
        snap = r.snapshot2()
        t0 = time.perf_counter()
        state_digest(snap)
        snap_hash.append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        r.snapshot2()
        snapshot_cached.append(time.perf_counter() - t0)
        if not legal:
            break
        pick = next((c for c in legal if c["label"] == "to_bp"),
                    None) or next((c for c in legal
                                   if c["label"].startswith("attack:")),
                                  None) or legal[0]
        t0 = time.perf_counter()
        r.respond(pick)
        t_resp += time.perf_counter() - t0
        responses.append(pick["label"])
    out["respond_roundtrip_avg_ms"] = round(
        1e3 * t_resp / max(1, len(responses)), 3)
    out["responses_in_battle_probe"] = len(responses)
    out["legal_enumeration_avg_us"] = round(
        1e6 * sum(legal_times) / max(1, len(legal_times)), 2)
    out["state_hash_avg_us"] = round(
        1e6 * sum(snap_hash) / max(1, len(snap_hash)), 2)
    out["snapshot2_cached_avg_us"] = round(
        1e6 * sum(snapshot_cached) / max(1, len(snapshot_cached)), 2)
    out["events_parsed"] = len(r.session.events)
    t0 = time.perf_counter()
    s = r.snapshot()
    out["snapshot_plain_ms"] = round(1e3 * (time.perf_counter() - t0), 3)
    out["plain_snapshot_cards"] = sum(
        len(v) for z in s["zones"].values() for v in z.values()) if s else 0
    r.close()

    r = make_runner(spec, extended=True, prefix=prefix)
    t0 = time.perf_counter()
    prompts = 0
    while r.at_prompt() and not r.win_info():
        p = r.prompt()
        legal, _ = r.legal(p)
        pick = next((c for c in legal if c["label"] in ("to_bp",)),
                    None) or next((c for c in legal
                                   if c["label"].startswith("attack:")),
                                  None) or legal[0]
        r.respond(pick)
        prompts += 1
        if prompts > 200:
            break
    out["three_be_full_battle_sec"] = round(time.perf_counter() - t0, 4)
    out["three_be_full_battle_prompts"] = prompts
    out["three_be_win"] = r.win_info()
    r.close()

    t0 = time.perf_counter()
    lethal = find_lethal(base, player=1, search_budget=20)
    out["lethal_search_time_sec"] = round(time.perf_counter() - t0, 4)
    out["lethal_search"] = {"status": lethal["status"],
                            "expansions": lethal["search"][
                                "decision_expansions"],
                            "engine_steps": lethal["search"]["engine_steps"]}
    spec2 = make_spec(mzone=[card(BE, 1, i) for i in range(2)])
    pre2 = turn2(spec2)
    t0 = time.perf_counter()
    nolethal = find_lethal({"spec": spec2, "prefix": pre2}, player=1,
                           search_budget=60)
    out["no_lethal_exhaustive_time_sec"] = round(time.perf_counter() - t0, 4)
    out["no_lethal_exhaustive"] = {
        "status": nolethal["status"],
        "expansions": nolethal["search"]["decision_expansions"],
        "engine_steps": nolethal["search"]["engine_steps"]}

    r = make_runner(spec, extended=True, prefix=prefix)
    snap = r.snapshot2()
    digest = state_digest(snap)
    t0 = time.perf_counter()
    for _ in range(10000):
        state_digest(snap)
    out["digest_10k_sec"] = round(time.perf_counter() - t0, 4)
    cache = {digest: True}
    t0 = time.perf_counter()
    for _ in range(10000):
        digest in cache
    out["cache_lookup_10k_sec"] = round(time.perf_counter() - t0, 4)
    r.close()
    out["state_reconstruct_vs_init_ratio"] = round(
        out["runner_init_with_prefix_sec"] / out["runner_init_v2_sec"], 3)
    measure_extra(out)
    return out


def run(out_path=None):
    out = measure_components()
    if out_path:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    return out


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    path = (sys.argv[1] if len(sys.argv) > 1
            else "experiments/circular_v2/r16_results/performance.json")
    print(json.dumps(run(path), ensure_ascii=False, indent=1, default=str))
