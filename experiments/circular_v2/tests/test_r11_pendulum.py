"""R11 tests: pendulum/yushen generic semantics and abstract operators."""
from collections import Counter

from experiments.circular_v2.r8 import core
from experiments.circular_v2.r8.semantics import SemanticSource
from experiments.circular_v2.r9 import patches as r9p, specs, solver
from experiments.circular_v2.r11 import semantics_r11
from experiments.circular_v2.r11 import pendulum as P, pendulum_ops as PO


def _facts(codes):
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    fx = src.load_all(list(codes))
    r9p.enrich_facts(src, fx)
    return src, fx


def test_enrich_704_pzone_and_proc():
    src, fx = _facts([70488851])
    effs = {e["id"]: e for e in fx[70488851]["effects"]}
    assert effs["e1"].get("pzone_effect") is True
    assert effs["e1"].get("pendulum_self_destroy") is True
    assert effs["e1"].get("option_choice")
    assert effs["e2"].get("proc_summon") == {
        "required_types": [0x40, 0x2000, 0x800000]}
    assert effs["e3"].get("trigger_extra_faceup") is True
    src.close()


def test_enrich_102_pzone_destroy_and_extra_recover():
    src, fx = _facts([10266279])
    effs = {e["id"]: e for e in fx[10266279]["effects"]}
    assert effs["e1"].get("pzone_effect") is True
    assert "pzone_destroy_draw" in (effs["e1"].get("actions") or ())
    assert effs["e1"].get("draw_n") == 2
    assert effs["e2"].get("cost_banish_deck") == 3
    e3 = effs["e3"]
    assert e3.get("trigger_extra_faceup") is True
    assert "LOCATION_EXTRA_FACEUP" in (
        (e3.get("selection") or {}).get("locations") or ())
    src.close()


def test_abstract_pzone_chain_and_pendulum_summon():
    src, fx = _facts([70488851, 10266279, 97556336])
    st = P.init_state({"hand": [70488851, 10266279, 97556336],
                       "deck": [], "extra": [], "grave": [], "removed": []})
    from experiments.circular_v2.r8.actions import generate_ops
    place704 = [s for _n, s in generate_ops(st, fx)
                if s.get("op") == "place_pzone" and s.get("actor") == 70488851]
    assert place704
    ns, _st = next((ns, s) for ns, s in generate_ops(st, fx)
                   if s.get("op") == "place_pzone" and
                   s.get("actor") == 70488851)
    nextops = list(generate_ops(ns, fx))
    assert any(s.get("op") == "pzone_destroy" for _n, s in nextops)
    ps_state = P.clone(ns)
    ps_state["pzone"] = {0: 70488851, 4: 10266279}
    ps_state["hand"] = Counter({97556336: 1})
    ps_ops = list(PO._pendulum_summon_ops(ps_state, fx, frozenset()))
    assert ps_ops
    step = ps_ops[0][1]
    assert step["op"] == "pendulum_summon"
    assert step["targets"] == [97556336]
    src.close()


def test_704_single_real_engine_search():
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    sp = specs.strict_hand_spec(core.ELF_CAND, [70488851], seed=7)
    fx = src.load_all(list(core.semantic_scope(sp)))
    row = solver.solve_goal(sp, {"hand": [10266279]}, src, fx,
                            declared_hand=sp["hand"],
                            max_expansions=200, time_limit=5.0)
    assert row["status"] == "engine_verified", row.get("exec")
    ops = [s.get("op") for s in row["plan"]["steps"]]
    assert ops[:3] == ["place_pzone", "pzone_destroy", "search"]
    src.close()
