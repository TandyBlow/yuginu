"""Engine-level cost measurements for Round-4 benchmarks."""
import time

from ..goaless_engine import drive_prefix2
from ..goaless_options import resolve_spec
from ..goaless_probes import rss_kb
from ..native_duel import DuelSession, find_root
from ..native_protocol import decode
from ..native_prompts import parse_prompt
from ..choice_filter import p0_legal_choices, prompt_choices
from ..replay import make_entry, prompt_hash
from ..resource_model import CardMeta, realized_features
from ..state_key import digest_key, state_key, tail_ctx
from ..scenarios import make_scenario
from .orders import make_order_fn


def _rep(fn, n=5):
    vals = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        vals.append(time.perf_counter() - t0)
    vals.sort()
    return {"cold": round(vals[0] * 1000, 3), "median": round(vals[len(vals) // 2] * 1000, 3),
            "min": round(vals[0] * 1000, 3), "max": round(vals[-1] * 1000, 3),
            "runs_ms": [round(v * 1000, 3) for v in vals], "samples": n}


def session_costs(spec, root, script_source="lua", reps=5):
    from script_model.engine.corpus import Corpus
    out = {}
    t = time.perf_counter()
    corpus = Corpus(root=root)
    out["corpus_create_ms"] = round((time.perf_counter() - t) * 1000, 3)
    vals = []
    for _ in range(reps):
        t0 = time.perf_counter()
        s = DuelSession(spec, mode="optimized", corpus=corpus, root=root,
                        extended=True, script_source=script_source,
                        strict_scripts=True)
        vals.append(time.perf_counter() - t0)
        s.close()
    vals.sort()
    out["session_create_ms"] = {"min": round(vals[0] * 1000, 3),
                                "median": round(vals[len(vals) // 2] * 1000, 3),
                                "max": round(vals[-1] * 1000, 3),
                                "runs_ms": [round(v * 1000, 3) for v in vals],
                                "samples": reps}
    s = DuelSession(spec, mode="optimized", corpus=corpus, root=root,
                    extended=True, script_source=script_source,
                    strict_scripts=True)
    try:
        t0 = time.perf_counter()
        ev = s.advance()
        out["initial_advance_ms"] = round((time.perf_counter() - t0) * 1000, 3)
        prompt = ev["prompt"]
        raw = bytes.fromhex(prompt["raw"])
        t0 = time.perf_counter()
        for _ in range(20):
            msgs = decode(raw)
        out["decode_ms_per_batch"] = round((time.perf_counter() - t0) / 20 * 1000, 4)
        t0 = time.perf_counter()
        for _ in range(20):
            parse_prompt(msgs[0])
        out["parse_prompt_ms"] = round((time.perf_counter() - t0) / 20 * 1000, 4)
        raw_choices, _ = prompt_choices(prompt)
        t0 = time.perf_counter()
        for _ in range(20):
            p0_legal_choices(prompt, resolve_spec(spec, "optimized"))
        out["legal_choices_ms"] = round((time.perf_counter() - t0) / 20 * 1000, 4)
        t0 = time.perf_counter()
        for _ in range(20):
            make_entry(raw_choices[0], prompt)
        out["response_entry_ms"] = round((time.perf_counter() - t0) / 20 * 1000, 4)
        t0 = time.perf_counter()
        for _ in range(20):
            prompt_hash(prompt)
        out["prompt_hash_ms"] = round((time.perf_counter() - t0) / 20 * 1000, 4)
        t0 = time.perf_counter()
        for _ in range(10):
            s._snap2_cache = None
            snap = s.snapshot2()
        out["snapshot2_ms"] = round((time.perf_counter() - t0) / 10 * 1000, 3)
        t0 = time.perf_counter()
        for _ in range(10):
            key = state_key(snap, prompt, raw_choices, s.events, (), 0, "optimized",
                            tail=tail_ctx([]))
            digest_key(key)
        out["state_key_hash_ms"] = round((time.perf_counter() - t0) / 10 * 1000, 4)
        meta = CardMeta(str(root / "cards.cdb"))
        try:
            t0 = time.perf_counter()
            for _ in range(10):
                realized_features(snap, snap, [], meta)
            out["resource_features_ms"] = round((time.perf_counter() - t0) / 10 * 1000, 4)
        finally:
            meta.close()
        out["script_source"] = s.script_source
        out["scripts_loaded"] = len(s.script_records)
        out["script_bytes"] = sum(r.get("bytes", 0) for r in s.script_records)
        out["script_hashes"] = {r["path"]: r["sha256"] for r in s.script_records
                                if r["source"] != "inline"}
    finally:
        s.close()
        corpus.close()
    return out


def prefix_replay_costs(spec, root, depth=30, order="default", script_source="lua"):
    r = drive_prefix2(spec, "optimized", [], root=root, order_fn=make_order_fn(order),
                      script_source=script_source, strict_scripts=True)
    if r["status"] != "decision":
        return {"status": r["status"], "depth": 0}
    prefix = []
    cur = r
    for _ in range(depth):
        if cur["status"] != "decision":
            break
        choice = cur["choices"][0]
        prefix = list(cur["prefix"]) + [make_entry(choice, cur["prompt"])]
        cur = drive_prefix2(spec, "optimized", prefix, root=root,
                            order_fn=make_order_fn(order), script_source=script_source,
                            strict_scripts=True)
    t0 = time.perf_counter()
    rr = drive_prefix2(spec, "optimized", prefix, root=root,
                       order_fn=make_order_fn(order), script_source=script_source,
                       strict_scripts=True)
    elapsed = time.perf_counter() - t0
    return {"status": rr["status"], "prefix_len": len(prefix),
            "replay_ms": round(elapsed * 1000, 3),
            "replay_steps": len(prefix), "messages": rr.get("delta_messages", 0),
            "responses": rr.get("delta_responses", 0), "prompts": rr.get("delta_prompts", 0),
            "replay_sec": rr.get("replay_sec"), "settle_sec": rr.get("settle_sec"),
            "script_source": rr.get("script_source")}


def engine_probe(root=None, script_source="lua", depth=30):
    root = root or find_root()
    spec = make_scenario()
    before, peak_before = rss_kb()
    costs = session_costs(spec, root, script_source=script_source)
    replay = prefix_replay_costs(spec, root, depth=depth, script_source=script_source)
    after, peak_after = rss_kb()
    return {"session_costs": costs, "prefix_replay": replay,
            "rss_kb_before": before, "rss_kb_after": after,
            "rss_peak_kb_before": peak_before, "rss_peak_kb_after": peak_after,
            "script_source": script_source}
