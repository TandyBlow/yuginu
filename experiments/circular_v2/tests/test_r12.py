"""R12 automated checks: extractor/index, retrieval, stats, verification."""
import json
import sqlite3

from experiments.circular_v2.r12 import common
from experiments.circular_v2.r12 import r11_stats_corrected as R11
from experiments.circular_v2.r12.compare_v2_lua import _probe
from experiments.circular_v2.r12.retrieve_target import discover
from experiments.circular_v2.r12.verify_scenarios import run_all


def test_index_full_pool_stats():
    con = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    n_cards = con.execute("select count(*) from card").fetchone()[0]
    n_prov = con.execute("select count(*) from provision").fetchone()[0]
    n_req = con.execute("select count(*) from requirement").fetchone()[0]
    con.close()
    assert n_cards == 13221
    assert n_prov > 80000
    assert n_req > 130000


def test_extractor_key_atoms():
    con = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    rows = set(con.execute(
        "select card_id,kind,name from provision "
        "where card_id in (41420027,29762407,31036355,79473793)").fetchall())
    con.close()
    assert (41420027, "capability", "negate_summon") in rows
    assert (29762407, "capability", "trap_same_turn") in rows
    assert (31036355, "op", "control_swap") in rows
    assert any(c == 79473793 and k == "capability" and n.startswith("negate")
               for c, k, n in rows)


def test_discover_generic_cli_and_provenance():
    res = discover(36458063, depth=1, ret_kwargs={
        "max_options": 4, "max_providers": 30, "max_cards": 10,
        "max_expansions": 200, "time_limit": 5.0, "max_combo": 2,
        "keep_child_options": 2, "max_transform": 10})
    assert res["card_name"] == "魔女的一击"
    assert res["routes"]
    assert "magic" not in json.dumps(res["meta"]).lower()
    r = res["routes"][0]
    assert r["satisfied"] and r["explanation_zh"]
    cands = res["candidates"]
    assert all("card_id" in c and "provider_side" in c for c in cands)
    prov = [c for c in cands if c.get("provider")]
    assert prov and prov[0]["provider"].get("provision")


def test_r11_corrected_paired_denominator():
    rows = [
        {"a_verified": True, "a_exec_solved": True,
         "budgets": {"2": {"solved": True, "outcome": "verified",
                           "policy_used": 0}}},
        {"a_verified": True, "a_exec_solved": True,
         "budgets": {"2": {"solved": False,
                           "outcome": "interrupted_with_interference",
                           "policy_used": 1}}},
        {"a_verified": False, "outcome_class": "search_incomplete",
         "budgets": {}},
    ]
    r = R11.correct_goal(rows)
    b = r["budgets"]["2"]
    assert b["n_paired"] == 2 and b["n_unknown"] == 1
    assert b["suppression_paired"] == 0.5
    assert b["suppression_lower_all_unknown_worst"] == 0.0
    raw = json.loads(R11.RAW.read_text(encoding="utf-8"))
    got = R11.correct_all(raw)
    assert got["goals"]["yaosheng_hana"]["budgets"]["2"][
        "suppression_paired"] == 0.333333
    assert got["goals"]["math_laplace"]["budgets"]["2"][
        "suppression_paired"] == 0.2


def test_v2_vs_raw_lua_probes():
    raw = _probe(str(common.CACHE / "index_raw.sqlite3"))
    v2 = _probe(str(common.CACHE / "index_v2.sqlite3"))
    assert all(raw.values())
    assert all(v2.values())


def test_directed_engine_verification_s1():
    recs = run_all(["s1_shenzhi"])
    assert len(recs) == 1
    assert all(recs[0]["checks"].values())
    assert recs[0]["stage"] == "engine-resolvable"
    assert recs[0]["result"]["actions"]
