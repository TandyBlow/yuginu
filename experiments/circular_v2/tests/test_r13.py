"""R13 unit and real-engine regression checks."""
import copy
from pathlib import Path

from experiments.circular_v2.r13.common import Ctx
from experiments.circular_v2.r13.builders import Builder
from experiments.circular_v2.r13.planner import Solver
from experiments.circular_v2.r13 import schema
from experiments.circular_v2.r13.exp_util import base_cfg, solvec
from experiments.circular_v2.r13.engine_verify import verify_plan
from experiments.circular_v2.r13.cegar import cegar_discover, ScopedRule

R13 = Path(__file__).resolve().parents[1] / "r13"
SOLVER_MODS = ("schema.py", "schema_parts.py", "builders.py",
               "builder_helpers.py", "reqs.py", "targets.py",
               "targets_place.py", "targets_ctrl.py", "chain.py",
               "events.py", "util_lists.py", "planner.py", "finalize.py",
               "explain.py", "naming.py", "cegar.py", "common.py",
               "engine_spec.py", "engine_driver.py", "engine_policy.py",
               "engine_policy_moves.py", "engine_labels.py",
               "engine_verify.py", "engine_levels.py",
               "engine_effect_check.py")


def test_profile_and_target_or_grouping():
    ctx = Ctx()
    s = Solver(ctx, base_cfg("D"))
    prof = s.profile_of(36458063, "e3")
    assert prof["card_type"] == "trap" and prof["active"]
    evs = [ev for it in prof["events"] + prof["events_any"]
           for ev in it["events"]]
    assert "EVENT_CHAIN_NEGATED" in evs
    assert any(o.get("op") == "destroy" for o in prof["provisions"]["ops"])
    moon = s.profile_of(14087893, "e1")
    groups = s._req_groups(moon)
    assert len(groups) == 2 and sorted(map(len, groups)) == [2, 2]


def test_builder_seed_and_zone_mapping():
    cfg = base_cfg("B")
    b = Builder(cfg)
    b.seed_initial([{"side": "opp", "zone": "MZONE", "card": 47297616,
                     "faceup": True}])
    assert b.has_initial("opp", "MZONE", 47297616)
    assert b.initial["opp_mzone"][0]["card"] == 47297616
    b.add_given("self", "SZONE", 36458063, faceup=False, set_flag=True)
    assert b.initial["our_szone"][0]["card"] == 36458063
    assert b.initial["our_szone"][0]["set"] is True


def test_planner_d_route_determinism_and_bindings():
    ctx = Ctx()
    cfg = base_cfg("D", max_nodes=600, time_limit=15.0, max_hand=4)
    plans1, _ = solvec(ctx, 36458063, cfg, effect_id="e3", max_plans=4)
    plans2, _ = solvec(ctx, 36458063, cfg, effect_id="e3", max_plans=4)
    assert plans1 and len(plans1) >= 2
    sig = lambda ps: [p["explanation_zh"] for p in ps]
    assert sig(plans1) == sig(plans2)
    pl = next(p for p in plans1 if 423585 in p["initial"]["hand_ids"])
    assert len(pl["initial"]["hand_ids"]) == 4
    ops = [(s["op"], s["card"]) for s in pl["schedule"]]
    assert ("set_trap", 36458063) in ops
    assert ("summon", 78700060) in ops
    ctrl = next(s for s in pl["schedule"] if s["card"] == 7672244)
    assert ctrl["target"][0]["card"] == 78700060
    assert any(s["op"] == "activate_card" and s["card"] == 36458063 and
               s["chain"] for s in pl["schedule"])
    assert not pl["open_conditions"]
    assert pl["variables"]


def test_solver_modules_have_no_card_hardcode_or_r12_route_imports():
    forbidden = ("36458063", "78700060", "7672244", "423585", "263926",
                 "79473793", "47297616", "65240384", "14087893",
                 "31036355", "41420027", "29762407")
    banned_imports = ("verify_cases", "verify_common", "verify_scenarios",
                      "r12_results", "engine_verification")
    for name in SOLVER_MODS:
        src = (R13 / name).read_text(encoding="utf-8")
        for cid in forbidden:
            assert cid not in src, (name, cid)
        for token in banned_imports:
            assert token not in src, (name, token)


def test_engine_verifies_d_route_l6():
    ctx = Ctx()
    cfg = base_cfg("D", max_nodes=600, time_limit=15.0, max_hand=4)
    plans, _ = solvec(ctx, 36458063, cfg, effect_id="e3", max_plans=4)
    pl = next(p for p in plans if 423585 in p["initial"]["hand_ids"])
    res = verify_plan(pl, replay=True)
    v = res["verification"]
    assert v["levels"] == {"L0": True, "L1": True, "L2": True, "L3": True,
                           "L4": True, "L5": True, "L6": True}
    assert v["failure_reason"] is None
    assert v["final_counts"]["1"]["hand"] == 0
    assert v["final_counts"]["1"]["grave"] == 5


def test_cegar_learns_scoped_rule_for_bad_activator():
    ctx = Ctx()
    cfg = base_cfg("D", max_nodes=600, time_limit=15.0, max_hand=4)
    out = cegar_discover(ctx, 36458063, cfg, effect_id="e3", max_iter=4,
                         max_plans=2, verify_replay=False)
    kinds = [(r["kind"], r["card"], r["effect"]) for r in out["rules"]]
    assert ("own_summon_trigger", 263926, "e4") in kinds
    assert out["final"] is not None
    lv = out["final"]["verification"]["levels"]
    assert lv["L2"] and lv["L4"] and lv["L5"]


def test_cegar_darklord_rule_scoped_not_card_ban():
    ctx = Ctx()
    cfg = base_cfg("D", max_hand=2, max_nodes=2500, time_limit=15.0,
                   max_plans=2,
                   seed_given=[{"side": "opp", "zone": "MZONE",
                                "card": 47297616, "faceup": True}])
    out = cegar_discover(ctx, 36458063, cfg, effect_id="e3", max_iter=4,
                         max_plans=2, verify_replay=False)
    rules = out["rules"]
    kinds = [(r["kind"], r["card"], r["effect"]) for r in rules]
    assert ("negates_target_activation", 47297616, "e3") in kinds
    assert out["final"] is None
    rule = ScopedRule("negates_target_activation", 36458063,
                      "EVENT_CHAIN_NEGATED", 47297616, "e3", "test", {})
    s = Solver(ctx, base_cfg("D"))
    prof = s.profile_of(47297616, "e3")
    assert rule(prof, "EVENT_CHAIN_NEGATED", "opp") is True
    assert rule(prof, "EVENT_SUMMON_NEGATED", "opp") is False
    assert 47297616 not in cfg.get("forbidden_cards", set())


def test_group_b_route_engine_l6():
    ctx = Ctx()
    cfg = base_cfg("B", max_nodes=500, time_limit=10.0)
    plans, _ = solvec(ctx, 36458063, cfg, effect_id="e1", max_plans=2)
    assert plans
    v = verify_plan(plans[0], replay=False)["verification"]
    assert v["levels"]["L5"] is True
    assert v["levels"]["L6"] is False and v["replay_diff"] is None
