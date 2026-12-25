from math import comb

from experiments.circular_v2.r256 import constraints as K
from experiments.circular_v2.r256 import deckspace as DS, degrade as DG
from experiments.circular_v2.r256 import eval_sem as ES, evaluate as EV
from experiments.circular_v2.r256 import paths as P, pools as PO, search as SR
from experiments.circular_v2.r256 import tactics as TA, tactics_slots as TS


def _load():
    pool = PO.load_pool("small")
    db = P.read_json(P.OUT / "tactics" / "small.json")
    sem = ES.build_sem(DS.main_cids(pool) + DS.extra_cids(pool),
                       cache_name="small")
    return pool, db["tactics"], sem


def test_pool_isolation_and_legality_rules():
    pool = PO.load_pool("small")
    assert PO.isolation_check(pool)["ok"]
    assert pool["main_cids"] == sorted(pool["main_cids"])
    assert pool["extra_cids"] == sorted(pool["extra_cids"])
    assert pool["no_original_counts"] and pool["no_deck_source_labels"]
    mains = DS.main_cids(pool)
    c = mains[0]
    bad = [c] * 4 + [x for x in mains if x != c][:36]
    assert K.validate_deck(bad, [], K.default_rules(copy_limit=3))["ok"] \
        is False
    r1 = K.default_rules(copy_limit=1)
    good = mains[:40]
    assert K.validate_deck(good, [], r1)["ok"] is True
    assert K.validate_deck(good[:-1] + [good[0]], [], r1)["ok"] is False
    ban = K.load_banlist()
    if ban.get("available"):
        rules = K.with_banlist(K.default_rules(copy_limit=3), "2026.1")
        assert K.card_cap(rules, 36521307) == 1


def test_tactic_slots_generic_cost_and_bind():
    plan = {
        "start": [1], "hand_init": [1, 2],
        "steps": [
            {"op": "activate", "card": 1, "effect": "e1",
             "costs": [{"cid": 2, "zone": "HAND"}]},
            {"op": "activate", "card": 1, "effect": "e2",
             "costs": [{"cid": 5, "zone": "DECK"}]},
        ],
        "outcomes": [{"card": 1, "eid": "e1", "moves": [
            {"op": "search", "target": 4, "from": "DECK"},
            {"op": "revive", "target": 3, "from": "GRAVE"}]}],
        "payoffs": ["search"],
    }
    si = TS.slots_from_r255(plan)
    t = TA.from_r255(plan, si)
    assert t["category"] == "pseudo_one"
    assert any(s["role"] == "generic_cost" for s in t["H"])
    assert any(s["role"] == "generic_deck_cost" for s in t["D"])
    assert t["required_main"][3] == 1 and t["required_main"][4] == 1
    assert t["required_main"][5] == 1
    asg = {s["slot"]: (99 if s["slot"] == "h1" else
                       (88 if s["role"] == "generic_deck_cost"
                        else s.get("source_cid") or s.get("cid")))
           for z in ("H", "D", "E") for s in t[z]}
    bound = TA.bind(t, asg)
    costs = [c["cid"] for st in bound["steps"] for c in
             st.get("costs") or ()]
    assert 99 in costs and 88 in costs and 2 not in costs


def test_evaluator_exact_small_deck_matches_combinatorics():
    main = [100, 100, 100] + [200] * 7
    sem = {100: {"hand_trap": True, "brick": False,
                 "unidentified": False, "compromise": True,
                 "normal_summonable": True, "has_actions": True,
                 "move_ops": ["search"], "trigger_events": ["X"]},
           200: {"hand_trap": False, "brick": True,
                 "unidentified": True, "compromise": False,
                 "normal_summonable": False, "has_actions": False,
                 "move_ops": [], "trigger_events": []}}
    tac = {"id": "t1", "source": "test", "engine_verified": True,
           "H": [{"slot": "h0", "zone": "HAND", "k": "named", "cid": 100}],
           "D": [{"slot": "d0", "zone": "DECK", "k": "named", "cid": 200}],
           "E": [], "category": "one_card", "tags": ["search"],
           "normal_summons": 0, "required_main": {100: 1, 200: 1},
           "required_extra": {}}
    r = EV.evaluate({"main": main, "extra": []}, [tac], sem, deep=True)
    denom = comb(10, 5)
    want = 1 - comb(7, 5) / denom
    assert r["denominator"] == denom
    assert abs(r["A"]["prob_any_startup"] - want) < 1e-12
    assert abs(r["D"]["prob_at_least_one"] - want) < 1e-12
    assert r["C"]["duplicates"]["prob_any_duplicate_name"] == 1.0
    assert r["C"]["bricks"]["prob_any_brick"] == 1.0


def test_optimizer_deterministic_legal_and_copy_limit():
    pool, tactics, sem = _load()
    rules = K.default_rules(copy_limit=3)
    groups = {"target": {t["id"] for t in tactics
                         if (t.get("goal") or {}).get("target") == 88021907}}
    outs = []
    for _ in range(2):
        s = SR.Search(pool, tactics, sem, rules, groups=groups, deep=True,
                      max_evals=10)
        b = s.run_axes(["target"], seed_modes=("tactic",), seed=256,
                       max_iters=3)
        rec = b.get("target") or s.evaluated[0]
        outs.append(rec)
    assert outs[0]["main"] == outs[1]["main"]
    assert outs[0]["extra"] == outs[1]["extra"]
    m = [c for c, n in outs[0]["main"].items() for _ in range(n)]
    e = [c for c, n in outs[0]["extra"].items() for _ in range(n)]
    assert K.validate_deck(m, e, rules)["ok"]
    r1 = K.default_rules(copy_limit=1)
    sd = DS.make_seed(pool, tactics, sem, r1, seed_tactics=None)
    m1 = [c for c, n in sd["main"].items() for _ in range(n)]
    assert len(m1) == 40 and len(set(m1)) == 40
    assert K.validate_deck(m1, [], r1)["ok"]


def test_degrade_controls_and_audit():
    pool, tactics, sem = _load()
    rules = K.default_rules(copy_limit=3)
    groups = {"target": {t["id"] for t in tactics
                         if (t.get("goal") or {}).get("target") == 88021907}}
    ctrls = {c["name"]: c for c in DG.build_controls(pool, tactics, sem,
                                                     rules, groups=groups)}
    assert ctrls["all_handtraps"]["handtrap"] > 0.99
    assert ctrls["all_handtraps"]["startup"] == 0
    assert ctrls["bricks"]["startup"] == 0
    assert ctrls["extra_unreachable"]["extra_used"] == 0
    assert ctrls["high_atk"]["vec"]["target"] < 0.05
    from experiments.circular_v2.r256 import audit as AU
    a = AU.run_audit(pool, tactics, sem, rules,
                     deck_main=[c for c, n in ctrls["all_starters"]["main"]
                                .items() for _ in range(n)],
                     deck_extra=[])
    assert a["checks"]["deck_order_invariance"]["ok"]
    assert a["checks"]["pool_order_invariance_seed"]["ok"]
