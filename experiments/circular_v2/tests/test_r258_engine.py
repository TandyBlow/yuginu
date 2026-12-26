from experiments.circular_v2.r258 import branch as BR
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import opp_samples as OS, routes as RT
from experiments.circular_v2.r258 import state_cases_board as SB
from experiments.circular_v2.r258 import state_cases_events as SE


def test_state_audit_subset():
    assert SB.case_xyz3()["overlays"] == 3
    assert SB.case_tokens()["rule_objects"] >= 1
    assert SE.case_effect_negated()["negations"]["effect_negated"] is True


def test_route_window_and_branch():
    samples = OS.natural_samples("yaosheng", n=1, seed0=50000)
    spec = OS.spec_for(samples[0], [14558127] + [U.NORMAL_FILLER] * 4,
                       U.our_deck(), U.our_extra("yaosheng"))
    route = RT.drive_route(spec, watch_cids=[14558127],
                           record_all_windows=True, collect_actions=True)
    assert route["window_count"] >= 1
    w = [x for x in route["windows"] if x.get("watch_hit_labels")][0]
    assert "opp_hand" not in w["public"]
    assert w["public"]["opp_hand_count"] >= 0
    b = BR.execute_branch(spec, route["actions"], w["prefix_len"],
                          card_cid=14558127)
    assert b["ok"] and b["chosen"]
    assert b["fixed_route_status"] in ("completed", "interrupted")
    ns = b["events_summary"]
    assert any(l["code"] == 14558127 for l in ns["links"])
