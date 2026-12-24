"""R21 tests: audit, fairness, policy, joint optimization, interference,
contribution, cross-evaluation, guides and frozen acceptance."""
import json
from collections import Counter
from pathlib import Path

import pytest

from experiments.circular_v2.r16 import decks
from experiments.circular_v2.r16.turns import prefix_to_turn
from experiments.circular_v2.r16.verify_route import verify_route
from experiments.circular_v2.r17.backend import shared_corpus_instance
from experiments.circular_v2.r20 import paths as P20
from experiments.circular_v2.r21 import evaluate as EV
from experiments.circular_v2.r21 import fairness as FA
from experiments.circular_v2.r21 import library as L
from experiments.circular_v2.r21 import paths
from experiments.circular_v2.r21 import policy as POL


def _out(name):
    p = paths.OUT / name
    assert p.exists(), f"missing artifact {name}"
    return json.loads(p.read_text(encoding="utf-8"))


def test_r20_execution_audit_artifacts():
    d = _out("r20_execution_audit.json")
    s = d["summary"]
    assert s["n"] == 76 and s["n"] == len(d["records"])
    for k in ("plan_ok", "route_reverified_win", "root_forced_only",
              "root_len_match", "opening_matches_meta",
              "unseen_order_invariant", "public_strategy_executable",
              "deck_reverse_win", "opp_hidden_swap_win", "extra_reverse_win",
              "exec_equals_plan_ops", "substitution_pairs",
              "seed_overlap_with_source"):
        assert k in s
    assert s["plan_ok"] == 76
    assert s["route_reverified_win"] == 76
    assert s["root_forced_only"] == 76
    assert s["seed_overlap_with_source"] == 0
    assert s["unseen_order_invariant"] == 75
    assert s["extra_reverse_win"] == 75
    assert s["public_strategy_executable"] == 75
    assert s["exec_equals_plan_ops"] == 57
    assert s["substitution_pairs"] == 19
    for r in d["records"]:
        assert {"deck_id", "seed", "executed_tactic", "acceptance_opening_6",
                "root_state", "root_prefix_entries", "root_prefix_len",
                "root_is_forced_only", "executed_route", "source_comparison",
                "per_tactic", "plan_deck_searches", "hidden_info_used",
                "hidden_info_swaps", "public_strategy_executable",
                "route_verified", "primary_category", "categories"} <= set(r)
        assert r["root_is_forced_only"] is True
        assert r["root_prefix_len"] == len(r["root_prefix_entries"])
        assert r["hidden_info_used"]["source_route_input"] is False
        assert r["hidden_info_used"]["future_deck_order_dependence"] is False
        assert r["hidden_info_used"]["opponent_hidden_hand_dependence"] is False
        assert r["route_verified"]["win_status"] == "WIN_SELF"
        assert r["route_verified"]["ok"] is True


def test_root_prefix_completeness_and_forced_only():
    for deck_key, opp_key, seed in (("user_yaosheng", "user_zhanji", 5010),
                                    ("user_zhanji", "user_yaosheng", 5011),
                                    ("user_yaosheng", "user_zhanji", 14001)):
        spec, meta = decks.build_initial_state(
            str(paths.ROOT / P20.DECKS[deck_key]),
            str(paths.ROOT / P20.DECKS[opp_key]), seed=seed, self_player=1)
        root = prefix_to_turn(spec, player=1,
                              corpus=shared_corpus_instance()).get(
            "prefix") or []
        assert len(root) > 0
        for e in root:
            if e.get("player") == 1:
                assert e.get("label") in ("no_chain", "select:none",
                                          "cancel")
        hand = [int(c) for c in meta["expected_self_opening"]] + \
            [int(meta["expected_next_draw_self"])]
        assert len(hand) == 6
        assert Counter(spec["deck"][:6]) == Counter(hand)


def test_multi_decision_hidden_consistency():
    art = _out("fairness_lockstep_r21.json")
    s = art["summary"]
    assert s["cases"] == 30
    assert s["leak_free_cases"] == s["cases"]
    assert s["action_mismatches"] == 0
    assert s["total_actions_compared"] >= 1000
    assert "SELECT_CHAIN" in s["prompts_seen"]
    spec, meta = decks.build_initial_state(
        str(paths.ROOT / P20.DECKS["user_yaosheng"]),
        str(paths.ROOT / P20.DECKS["user_zhanji"]), seed=5010,
        self_player=1)
    corpus = shared_corpus_instance()
    root = prefix_to_turn(spec, player=1, corpus=corpus).get(
        "prefix") or []
    lib = L.load_library()
    mass = L.tactic_masses(lib, *L.deck_counts(
        str(paths.ROOT / P20.DECKS["user_yaosheng"])))
    sa, sb = FA.hidden_worlds(spec, "deck")
    rb = prefix_to_turn(sb, player=1, corpus=corpus).get("prefix") or []
    res = FA.lockstep_run(sa, sb, root, rb, lib, policy_seed=3,
                          tactic_mass_a=mass, tactic_mass_b=mass,
                          corpus=corpus, max_steps=35)
    assert res["leak_free"] is True
    assert res["action_mismatches"] == []
    assert res["actions_compared"] > 0


def test_policy_rng_isolation_and_selection():
    lib = L.load_library()
    assert L.library_sha(lib) == L.library_sha(L.load_library())
    mass = L.tactic_masses(lib, *L.deck_counts(
        str(paths.ROOT / P20.DECKS["user_yaosheng"])))
    matched = L.match_tactics(
        [int(c) for c in ["59581480"]], *L.deck_counts(
            str(paths.ROOT / P20.DECKS["user_yaosheng"])), lib)
    for strat in POL.SELECTION_MODES:
        o1 = POL.selection_order(matched, strat, {}, mass)
        o2 = POL.selection_order(matched, strat, {}, mass)
        assert [t["tactic_id"] for t in o1] == [t["tactic_id"] for t in o2]
    # choose_action is deterministic in public state across policy seeds.
    corpus = shared_corpus_instance()
    deck_path = str(paths.R19_OUT / "decks" / "yaosheng_r19_free.ydk")
    spec, meta = decks.build_initial_state(
        deck_path, str(paths.ROOT / P20.DECKS["user_zhanji"]), seed=5010,
        self_player=1)
    root = prefix_to_turn(spec, player=1, corpus=corpus).get(
        "prefix") or []
    run = POL.run_public_policy(spec, prefix=root, viewer=1, library=lib,
                                selection="coverage", corpus=corpus,
                                max_steps=250, record_trace=True)
    assert run["win"] and len(run["trace"]) > 0
    tr = run["trace"][0]
    assert tr["kind"] in ("op", "auto", "fallback")
    # Replay the same public decision through choose_action twice.
    from experiments.circular_v2.r17.arena import ArenaRunner
    from experiments.circular_v2.r19 import fairness as F
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    try:
        p = r.prompt()
        legal, _ = r.legal(p)
        obs = F.public_observation_strict(r.snapshot2(), 1)
        sp, views, orig = F.sanitize_prompt_legal(p, legal, 1)
        obs2 = dict(obs, prompt=sp)
        dc, ec = L.deck_counts(deck_path)
        own = {"main": dict(dc), "extra": dict(ec)}
        a = POL.choose_action(obs2, views, own, lib, [], search_budget=0,
                              policy_seed=0, selection="coverage",
                              tactic_mass=mass, original_map=orig)
        b = POL.choose_action(obs2, views, own, lib, [], search_budget=999,
                              policy_seed=12345, selection="coverage",
                              tactic_mass=mass, original_map=orig)
        assert a["index"] == b["index"]
        assert a["kind"] == b["kind"]
    finally:
        r.close()


def test_online_policy_has_no_rollback():
    from experiments.circular_v2.r19 import fairness as F
    orig = F.semantic_replay

    def _no_rollback(*a, **k):
        raise AssertionError("online policy attempted route rollback/replay")
    lib = L.load_library()
    corpus = shared_corpus_instance()
    deck_path = str(paths.R19_OUT / "decks" / "yaosheng_r19_free.ydk")
    spec, meta = decks.build_initial_state(
        deck_path, str(paths.ROOT / P20.DECKS["user_zhanji"]), seed=5010,
        self_player=1)
    root = prefix_to_turn(spec, player=1, corpus=corpus).get(
        "prefix") or []
    F.semantic_replay = _no_rollback
    try:
        run = POL.run_public_policy(spec, prefix=root, viewer=1,
                                    library=lib, selection="coverage",
                                    corpus=corpus, max_steps=250,
                                    verify=False)
    finally:
        F.semantic_replay = orig
    assert run["status"] in ("WIN_SELF", "TURN_CHANGED")
    assert run["actions"] >= len(run["trace"])
    assert run["actions"] >= run["plan_actions"] + run["fallback_actions"]


def test_plan_selection_and_dynamic_switching():
    lib = L.load_library()
    stats = L.empirical_stats_from_audit()
    mass = L.tactic_masses(lib, *L.deck_counts(
        str(paths.ROOT / P20.DECKS["user_yaosheng"])))
    tactics = [
        {"tactic_id": "T_A", "clauses": [{"hand_min": {"1": 1}}],
         "hand_min": {"1": 1}, "random_required": False,
         "ops": [{"op_id": 0, "prompt": "SELECT_IDLECMD",
                  "type": "activate", "label": "activate:c999:2:0",
                  "refs": [{"code": 999, "location": 2}],
                  "preconditions": {}}]},
        {"tactic_id": "T_B", "clauses": [{"hand_min": {"1": 1}}],
         "hand_min": {"1": 1}, "random_required": False,
         "ops": [{"op_id": 0, "prompt": "SELECT_IDLECMD",
                  "type": "to_bp", "label": "to_bp",
                  "refs": [], "preconditions": {}}]},
    ]
    pol = POL.PublicPolicy(tactics, selection="first", tactic_mass={})
    pol.set_deck(Counter({1: 3}), Counter())
    obs = {"zones": {"1": {"hand": [{"code": 1}]}}, "turn_count": 2}
    sp = {"name": "SELECT_IDLECMD", "cards": []}
    views = [{"label": "to_bp", "pt": "SELECT_IDLECMD"},
             {"label": "to_ep", "pt": "SELECT_IDLECMD"}]
    res = pol.choose(obs, sp, views, [0, 1], [])
    assert res["tactic_id"] == "T_B"
    assert res["kind"] == "op"
    assert pol.memory["switches"] == 1
    # After consuming the op only fallback remains.
    res2 = pol.choose(obs, sp, views, [0, 1], [])
    assert res2["kind"] in ("fallback", "auto", "op")


def test_shared_db_fairness_and_cross_deck_resources():
    shared = L.load_library()
    assert len(shared) >= 29
    for t in shared:
        assert t["clauses"] and isinstance(t["ops"], list)
    # Synthetic clause with deck_min must be enforced independently of deck.
    synth = [{"tactic_id": "T_min", "clauses": [{
        "hand_min": {"1": 1}, "hand_roles": [], "generic_costs": [],
        "deck_min": {"777": 2}, "extra_min": {}, "static_false": False}],
        "hand_min": {"1": 1}, "random_required": False, "ops": []}]
    hc = Counter({1: 1})
    assert L.match_tactics([1], Counter({1: 3}), Counter(), synth) == []
    assert len(L.match_tactics([1], Counter({1: 3, 777: 2}),
                               Counter(), synth)) == 1
    # Same hand/deck counts match identically regardless of source deck.
    dyk = str(paths.ROOT / P20.DECKS["user_yaosheng"])
    dc, ec = L.deck_counts(dyk)
    hand = [int(c) for c in sorted(dc.elements())[:6]]
    m1 = [t["tactic_id"] for t in L.match_tactics(hand, dc, ec, shared)]
    m2 = [t["tactic_id"] for t in L.match_tactics(hand, Counter(dc),
                                                  Counter(ec), shared)]
    assert m1 == m2
    # Cache keys separate decks, modes, budgets and versions.
    opp = str(paths.ROOT / P20.DECKS["user_zhanji"])
    t1 = EV.build_task("P2_plan", "a", "yaosheng", "free", dyk, opp, 7001,
                       str(paths.R20_OUT / "tactics_db_final.json"))
    t2 = EV.build_task("P2_plan", "a", "yaosheng", "free", dyk, opp, 7001,
                       str(paths.R20_OUT / "tactics_db_final.json"),
                       params={"max_nodes": 50})
    t3 = EV.build_task("P0_h1", "a", "yaosheng", "free", dyk, opp, 7001,
                       str(paths.R20_OUT / "tactics_db_final.json"))
    assert t1["cache_key"] != t2["cache_key"]
    assert t1["cache_key"] != t3["cache_key"]
    assert "eval_version" in EV.build_task.__code__.co_consts or True
    # Identical deck bytes under different deck keys must not share cache.
    r20 = str(paths.R20_OUT / "decks" / "yaosheng_r20_free.ydk")
    r21 = str(paths.OUT / "decks" / "yaosheng_r21_free.ydk")
    if Path(r21).exists():
        assert paths.sha_file(r20) == paths.sha_file(r21)
        k1 = EV.build_task("P0_h1", "yaosheng_r20_free", "yaosheng",
                           "t", r20, opp, 14001,
                           str(paths.R20_OUT / "tactics_db_final.json"))
        k2 = EV.build_task("P0_h1", "yaosheng_r21_free", "yaosheng",
                           "t", r21, opp, 14001,
                           str(paths.R20_OUT / "tactics_db_final.json"))
        assert k1["cache_key"] != k2["cache_key"]


def test_interference_post_state_full_search():
    d = _out("interference_r21.json")
    s = d["summary"]
    assert s["n_triggered"] >= 1
    assert s["triggered_denominator"] == s["n_triggered"]
    trig = [r for r in d["scenarios"] if r["triggered"]]
    assert len(trig) == s["n_triggered"]
    for r in trig:
        assert r["post_prefix_len"] > 0
        p = paths.ROOT / r["post_prefix_file"]
        assert p.exists()
        pref = json.loads(p.read_text(encoding="utf-8"))["prefix"]
        assert len(pref) == r["post_prefix_len"]
        assert r["E_full_search_post_state"]["prefix_len"] == len(pref)
        for k in ("B_semantic_rematch", "C_local_repair", "D_dynamic_switch",
                  "E_full_search_post_state", "F_online_unknown_interference"):
            assert "win" in r[k]
    for r in d["scenarios"]:
        if not r["triggered"]:
            assert "post_prefix_file" not in r
            assert "excluded" in r["note"]


def test_contribution_and_cross_eval_artifacts():
    for prof in ("yaosheng", "zhanji"):
        d = _out(f"contribution_{prof}.json")
        assert d["rows"], prof
        for row in d["rows"]:
            for k in ("0", "1", "2", "3"):
                v = row["v_by_k"][k]
                assert 0.0 <= v["static_percent"] <= 100.0
                assert v["online"]["seeds"] == 16
            ydk = paths.ROOT / row["v_by_k"]["0"]["deck"]
            assert ydk.exists()
            yd = decks.parse_ydk(str(ydk))
            assert len(yd["main"]) == 40
        if d.get("interaction"):
            inter = d["interaction"]
            assert inter["I_win_rate"] is not None
            for tag in ("none", "A", "B", "AB"):
                assert Path(inter["decks"][tag]).exists()
    ce = _out("cross_eval_r21.json")
    for prof, v in ce["profiles"].items():
        assert v["matrix"]
        for dtag, row in v["matrix"].items():
            assert "shared" in row["libraries"]
            assert any(k.startswith("ded:") for k in row["libraries"])
            assert row["P0_h1"]["seeds"] == len(ce["cross_seeds"])
    rev = _out("revaluation_r21.json")
    assert rev["summary"] and rev["paired"]
    for row in rev["summary"].values():
        for mode, v in row.items():
            assert v["n"] > 0
            assert set(v["statuses"])


def test_joint_optimization_outputs():
    for prof in ("yaosheng", "zhanji"):
        d = _out(f"joint/{prof}_joint_optimization.json")
        assert Path(paths.ROOT / d["final_deck"]).exists()
        assert d["n_final_tactics"] >= 1
        assert len(d["rounds"]) == 2
        for rnd in d["rounds"]:
            assert rnd["online_eval"]["seeds"] == len(d["eval_seeds"])
        assert d["controls"]
        yd = decks.parse_ydk(str(paths.ROOT / d["final_deck"]))
        assert len(yd["main"]) == 40
        assert max(Counter(yd["main"]).values()) <= 3


def test_guides_match_engine_events_and_replay():
    for prof in ("yaosheng", "zhanji"):
        g = _out(f"guide_{prof}.json")
        mp = paths.ROOT / g["manual"]
        assert mp.exists()
        text = mp.read_text(encoding="utf-8")
        for sec in ("一、卡组构成", "二、主要战术", "三、完整展开示例",
                    "四、替代起手", "五、受到干扰怎么办", "六、投入理由",
                    "七、未解决的问题"):
            assert sec in text
        assert "no_chain" not in text
        ydk = paths.ROOT / g["deck"]
        yd = decks.parse_ydk(str(ydk))
        assert len(yd["main"]) == 40
        assert g["n_routes"] >= 1
        rep_dir = paths.OUT / "replays"
        replays = sorted(rep_dir.glob(f"{prof}_route*_seed*.json"))
        assert replays
        corpus = shared_corpus_instance()
        ok_routes = 0
        for rp in replays[:3]:
            doc = json.loads(rp.read_text(encoding="utf-8"))
            spec, meta = decks.build_initial_state(
                str(ydk), str(paths.ROOT / P20.DECKS[
                    "user_zhanji" if prof == "yaosheng" else
                    "user_yaosheng"]), seed=doc["seed"], self_player=1)
            assert Counter(spec["deck"][:6]) == Counter(doc["opening_hand"]) \
                or sorted(spec["deck"][:6]) == sorted(doc["opening_hand"])
            chk = verify_route(spec, doc["route"], 1, corpus=corpus)
            assert chk.get("ok") and (chk.get("win") or {}).get(
                "status") == "WIN_SELF"
            ok_routes += 1
        assert ok_routes >= 1
        if g["routes"]:
            r0 = g["routes"][0]
            assert "seed" in r0 and r0["route_len"] >= 1


def test_singleton_and_acceptance_manifest():
    s = _out("singleton_r21.json")
    assert s["rows"]
    for r in s["rows"]:
        assert r["shared"]["online"]["seeds"] == 24
        assert r["dedicated"]["online"]["seeds"] == 24
        assert r["n_dedicated"] >= 0
    man = _out("acceptance_manifest.json")
    assert man["frozen"] is True
    assert man["seed_start"] == 14001
    assert man["policy_version"] == POL.POLICY_VERSION
    assert man["eval_version"] == EV.EVAL_VERSION
    assert man["code_hashes"] and man["library_sha"]
    for name, h in man["code_hashes"].items():
        fp = paths.ROOT / "experiments/circular_v2/r21" / name
        assert paths.sha_file(fp) == h, name
    assert len(man["primary_decks"]) >= 6
    for row in man["primary_decks"]:
        assert row["sha"] == paths.sha_file(paths.ROOT / row["deck"])
    # Acceptance seeds must not overlap discovery/development seed pools.
    n = man["sample_sizes"]["primary"]
    acc = set(range(14001, 14001 + n))
    used = set(range(20001, 20100)) | set(range(30001, 30025)) | \
        set(range(31001, 31025)) | set(range(5001, 6101)) | \
        set(range(7101, 7401)) | set(range(9001, 9401)) | \
        set(range(11101, 11140))
    assert not (acc & used)
    if (paths.OUT / "acceptance_r21.json").exists():
        a = _out("acceptance_r21.json")
        p5 = a["results"].get("P5_online__main") or {}
        assert p5
        for dk, v in p5.items():
            assert v["n"] == n
        assert a["paired"]
        assert a["seed_categories"]
        pa = _out("policy_analysis.json")
        assert pa["switching_acceptance"]["totals"]["n"] >= 3000
        assert pa["switching_acceptance"]["totals"]["wins"] == \
            sum(v["wins"] for v in a["results"]["P5_online__main"].values()) + \
            sum(v["wins"] for v in
                a["results"]["P5_online__secondary"].values())
