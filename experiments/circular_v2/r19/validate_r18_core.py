"""Frozen R18 searcher validation: core case runner and config matrix."""
import hashlib
import subprocess
import time
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from . import paths

CONFIGS = {
    "raw_dfs": {"algo": "H0"},
    "H1_v2_order": {"algo": "H1", "ordering": "v2", "use_v2": False},
    "H1_no_v2_order_r16": {"algo": "H1", "ordering": "r16", "use_v2": False},
    "H1_engine_order": {"algo": "H1", "ordering": "raw_engine", "use_v2": False},
    "H1_default_v2_heur": {"algo": "H1", "ordering": "v2", "use_v2": True},
    "H2_beam8": {"algo": "H2", "beam_width": 8},
    "H3_best_first": {"algo": "H3"},
    "H4_mcts": {"algo": "H4"},
    "H5_plan_best_first": {"algo": "H5"},
}
CORE_CONFIGS = ["raw_dfs", "H1_v2_order", "H1_no_v2_order_r16",
                "H1_engine_order", "H1_default_v2_heur"]
EXTRA_CONFIGS = ["H2_beam8", "H3_best_first", "H4_mcts", "H5_plan_best_first"]
BUDGET_STEPS = [(80, 2.0), (400, 5.0), (1500, 15.0)]
EXTENDED_STEP = (5000, 60.0)


def sha256_file(path):
    h = hashlib.sha256()
    h.update(Path(path).read_bytes())
    return h.hexdigest()


def freeze_manifest():
    r18_dir = paths.ROOT / "experiments/circular_v2/r18"
    files = {}
    for p in sorted(r18_dir.glob("*.py")):
        files[paths.rel(p)] = sha256_file(p)
    for name in ("testset_queries.json", "testset_answers.json",
                 "testset_manifest.json"):
        p = paths.R18_OUT / name
        if p.exists():
            files[paths.rel(p)] = sha256_file(p)
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=paths.ROOT,
            text=True).strip()
    except Exception:
        head = None
    out = {"commit_head": head, "r18_frozen": files,
           "note": "R18 search code is used unmodified; queries only"}
    paths.write_json(paths.OUT / "r18_freeze.json", out)
    return out


def load_cases():
    q = paths.read_json(paths.R18_OUT / "testset_queries.json")
    return q["cases"]


def reference_signatures():
    ans = paths.read_json(paths.R18_OUT / "testset_answers.json")["answers"]
    return {cid: semantic_sig(rec.get("route") or [])
            for cid, rec in ans.items()}


def semantic_sig(route):
    """Route identity ignoring prompt-enumeration index sequences."""
    out = []
    for e in route:
        lab = e.get("label", "")
        parts = lab.split(":")
        if parts and parts[0] == "select" and len(parts) >= 4:
            parts[-1] = "*"
        out.append((e.get("pt"), ":".join(parts)))
    return hashlib.sha1(repr(out).encode()).hexdigest()[:16]


def prepare(case, corpus):
    self_deck, opp_deck = paths.R18_GROUPS[case["group"]]
    spec, meta = decks.build_initial_state(
        self_deck, opp_deck, seed=case["seed"], self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    return spec, meta, adv["prefix"]


def run_one(task):
    """Execute one (case, config, budget, time) search; no answer access."""
    from ..r18 import paths as r18paths  # noqa: F401
    corpus = shared_corpus_instance()
    case = task["case"]
    cfg = dict(CONFIGS[task["config"]])
    spec, meta, prefix = prepare(case, corpus)
    t0 = time.perf_counter()
    rec = run_search(
        spec, prefix=prefix, player=1, algo=cfg["algo"],
        budget=task["budget"], time_limit=task["time_limit"],
        information_mode="public_info",
        use_v2=cfg.get("use_v2", True),
        ordering=cfg.get("ordering", "v2"),
        beam_width=cfg.get("beam_width", 8),
        verify=True, corpus=corpus)
    elapsed = round(time.perf_counter() - t0, 3)
    route = rec.get("route") or []
    own = [e for e in route if e.get("player") == 1]
    first_own = own[0].get("label") if own else None
    st = rec.get("stats") or {}
    conds = rec.get("conditions") or {}
    replay = rec.get("independent_replay") or {}
    return {
        "case_id": case["case_id"], "category": case["category"],
        "split": case["split"], "group": case["group"], "seed": case["seed"],
        "config": task["config"], "budget": task["budget"],
        "time_limit": task["time_limit"],
        "status": rec.get("status"), "found": bool(rec.get("found")),
        "verified": bool(rec.get("found") and replay.get("ok") is True),
        "replay": replay, "route_len": len(route),
        "route_sig": semantic_sig(route) if route else None,
        "first_own_action": first_own,
        "expansions": st.get("decision_expansions"),
        "engine_steps": st.get("engine_steps"),
        "elapsed_sec": elapsed,
        "budget_exhausted": conds.get("budget_exhausted"),
        "time_exhausted": conds.get("time_exhausted"),
        "limit_hit": conds.get("limit_hit"),
        "unsupported": conds.get("unsupported"),
        "error": conds.get("error"),
        "opening_hand": list(meta["expected_self_opening"]) +
                        [meta["expected_next_draw_self"]],
        "self_deck": case["self_deck"], "opp_deck": case["opp_deck"],
        "opponent_policy": "decline", "search_seed": 1,
        "search_config": cfg,
    }


def tasks_for(cases, configs, steps):
    out = []
    for cfg in configs:
        for budget, tl in steps:
            for case in cases:
                out.append({"case": case, "config": cfg,
                            "budget": budget, "time_limit": tl})
    return out
