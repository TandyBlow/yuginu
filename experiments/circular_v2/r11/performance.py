"""P0-M performance and cache measurements for R11 components."""
import json
import time

from ..r8.semantics import SemanticSource
from ..r10 import routes as R
from . import common, interference as IF, policies as POL, semantics_r11
from . import suppression as SUP


def _rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
    except Exception:
        return None


def _load_records():
    p = common.OUT / "endboards" / "endboards_E.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()
            if x.strip()]


def run(out_dir=None):
    out_dir = out_dir or common.ensure("performance")
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    recs = _load_records()
    out = {"schema": "r11_performance_v1", "rss_mb_start": _rss_mb(),
           "timings": {}, "counts": {}}
    if recs:
        rec = recs[0]
        t0 = time.perf_counter()
        rp = IF.replay(rec, corpus=src.corpus)
        replay_sec = round(time.perf_counter() - t0, 4)
        if rp.get("ok"):
            rp["session"].close()
            if rp.get("owns_corpus") and hasattr(rp.get("corpus"), "close"):
                rp["corpus"].close()
        out["timings"]["prefix_replay_sec"] = replay_sec
        acts = IF.list_opponent_actions(rec, corpus=src.corpus, max_unique=4)
        if acts:
            t0 = time.perf_counter()
            res = IF.probe_action(rec, [acts[0]], corpus=src.corpus)
            probe_sec = round(time.perf_counter() - t0, 4)
            out["timings"]["interference_probe_one_action_sec"] = probe_sec
            out["counts"]["probe_single_responses"] = len(
                res.get("single_responses") or ())
            out["counts"]["probe_windows"] = len(
                res.get("baseline_windows") or ())
        live, opp = SUP.opp_spec_from_record(rec)
        codes = SUP._scope_codes(live, opp)
        t0 = time.perf_counter()
        SUP._facts_for(src, codes)
        miss_sec = round(time.perf_counter() - t0, 4)
        t0 = time.perf_counter()
        SUP._facts_for(src, codes)
        hit_sec = round(time.perf_counter() - t0, 6)
        out["timings"]["facts_first_load_sec"] = miss_sec
        out["timings"]["facts_cache_hit_sec"] = hit_sec
        out["counts"]["facts_cache_entries"] = len(SUP._FACTS)
        facts = SUP._facts_for(src, codes)
        t0 = time.perf_counter()
        plan = SUP.solve_opponent(opp, R.HANA, src, facts)
        out["timings"]["opponent_empty_solve_sec"] = round(
            time.perf_counter() - t0, 4)
        if plan["verified"]:
            for budget in (1, 2):
                pol = POL.ResponsePolicy(mode="first_legal", budget=budget)
                t0 = time.perf_counter()
                SUP.execute(live, rec["actions"], plan["plan"], R.HANA,
                            facts, src, active_player=1, policy=pol)
                out["timings"][f"one_{budget}_interference_search_sec"] = \
                    round(time.perf_counter() - t0, 4)
    # aggregate timings from saved result files
    for name, path, key in (
            ("yushen", common.OUT / "yushen" / "matrix_r11.json", "rows"),
            ("cross_engine", common.OUT / "cross" / "engine_r10_150.json",
             "records"),
            ("suppression", common.OUT / "suppression" / "suppression.json",
             None),
            ("interference", common.OUT / "interference" /
             "matrix_r11.json", "rows")):
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        recs_n = len(data.get(key) or ()) if key else None
        elapsed = data.get("elapsed_sec") or data.get("elapsed")
        out["counts"][name] = {
            "elapsed_sec": elapsed,
            "samples": recs_n,
            "samples_per_sec": (round(recs_n / elapsed, 4)
                                if recs_n and elapsed else None),
        }
        if name == "yushen":
            from collections import Counter
            c = Counter(r.get("status") for r in data.get("rows") or ())
            out["counts"][name]["budget_exhausted_ratio"] = round(
                c.get("budget_exhausted", 0) / max(1, sum(c.values())), 4)
            out["counts"][name]["statuses"] = dict(c)
        if name == "cross_engine":
            from collections import Counter
            c = Counter(r.get("outcome") for r in data.get("records") or ())
            out["counts"][name]["outcomes"] = dict(c)
    out["rss_mb_end"] = _rss_mb()
    common.write_json(out_dir / "performance.json", out)
    src.close()
    return out


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=1))
