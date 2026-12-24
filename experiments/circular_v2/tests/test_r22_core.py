"""R22 core regressions: cold-start, extraction invariants and replay."""
import json
from pathlib import Path

import pytest

from experiments.circular_v2.r16 import decks
from experiments.circular_v2.r16.verify_route import verify_route
from experiments.circular_v2.r17.backend import shared_corpus_instance
from experiments.circular_v2.r22 import coldstart as CS
from experiments.circular_v2.r22 import executor as EX
from experiments.circular_v2.r22 import extract as EXT
from experiments.circular_v2.r22 import graph as GR
from experiments.circular_v2.r22 import paths
from experiments.circular_v2.r22 import plan_apply as PA
from experiments.circular_v2.r22 import plan_state as PS
from experiments.circular_v2.r22 import repair as RP
from experiments.circular_v2.r22 import resources as RS

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/circular_v2/r22_results"


def _load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_composed_win_artifact_cross_trajectory_and_failure_sources():
    art = _load("zhanji_composed_win.json")
    assert art["seed"] == 14003 and art["goal"]["kind"] == "lethal"
    assert len(art["steps"]) >= 2
    assert art["provenance"]["must_be_cross_trajectory"] is True
    assert art["provenance"]["common_support_tags"] == []
    assert art["provenance"]["uses_failure_only_tactic"] is True
    seeds = set()
    for s in art["steps"]:
        for tag in s["support_tags"]:
            seeds.add(tag.split(":")[1])
    assert len(seeds) >= 4
    assert art["steps"][1]["source"]["win"] is False
    assert art["steps"][3]["source"]["win"] is False
    ex = art["execution"]
    assert ex["win"] is True and ex["verified"] is True
    assert ex["ops_done"] == ex["ops_total"] == 54
    assert ex["final_state"]["lp"][0] == 0
    assert 68934651 in ex["final_state"]["mzone_codes"]
    assert len(art["repair_attempts"]) == 12
    assert art["repair_attempts"][-1]["win"] is True


def test_composed_win_replays_on_original_engine():
    art = _load("zhanji_composed_win.json")
    spec, _ = decks.build_initial_state(
        str(ROOT / art["deck"]), str(ROOT / art["opp"]),
        seed=art["seed"], self_player=1)
    chk = verify_route(spec, art["execution"]["route"], 1,
                       corpus=shared_corpus_instance())
    assert chk.get("ok") is True
    assert (chk.get("win") or {}).get("status") == "WIN_SELF"


def test_repair_classification_and_trust_not_deleted():
    assert RP.classify_failure({"type": "op_not_available",
                                "op_type": "activate"}) == \
        "missing_activation_condition"
    assert RP.classify_failure({"type": "goal_not_met"}) == \
        "goal_resource_shortfall"
    assert RP.classify_failure({"type": "time_limit"}) == \
        "time_or_engine_limit"
    trust = {}
    RP.update_trust(trust, [{"tactic_id": "t1"}],
                    failures="missing_activation_condition")
    assert trust["t1"]["status"] == "suspect"
    assert trust["t1"]["failures"] == 1
    RP.update_trust(trust, [{"tactic_id": "t1"}], succeeded=True)
    assert trust["t1"]["status"] == "verified"
    assert trust["t1"]["successes"] == 1
    assert trust["t1"]["failures"] == 1


def test_coldstart_blocks_historical_paths_and_allows_engine_db():
    assert CS._forbidden("experiments/circular_v2/r21/paths.py") is True
    assert CS._forbidden("experiments/circular_v2/r22/paths.py") is False
    with CS.guard("pytest", audit=False) as g:
        with pytest.raises(CS.ColdStartViolation):
            open(ROOT / "experiments/circular_v2/r21/paths.py",
                 "r", encoding="utf-8").read()
        with open(paths.CARD_DB, "rb") as f:
            f.read(16)
    assert any("r21" in v["path"] for v in g["violations"])
    assert any(p.endswith("cards.cdb") for p in g["allowed_engine_reads"])
    deck = ROOT / "experiments/circular_v2/r22/decks/hero_third.ydk"
    assert paths.sha_file(deck)
    assert "r22_results" not in str(paths.COLD)


def test_dynamic_generic_output_binding_preserves_object_identity():
    st = PS.initial_state({"deck": [20455229], "hand": [20455229],
                           "extra": []}, opp_lp=8000)
    st["cards"]["hand"].clear()
    st["cards"]["mzone"] = {20455229: 1}
    req = {"kind": "generic_card", "zone": "mzone",
           "patterns": ["monster"], "count": 1, "consume": True,
           "var": "v0"}
    edge = {
        "inputs_detail": [], "consumes_detail": [req],
        "outputs_detail": [{"kind": "card", "code": 999999,
                            "zone": "grave", "count": 1, "var": "o0"}],
        "bindings": [{"from_var": "v0", "to_var": "o0",
                      "relation": "moved_from_field_generic",
                      "to_zone": "grave", "from_zone": "mzone"}],
        "restrictions": [],
    }
    res = PA.apply_edge(edge, st)
    assert len(res) == 1
    ns = res[0]["state"]
    assert ns["cards"]["mzone"] == {}
    assert ns["cards"]["grave"] == {20455229: 1}
    assert 999999 not in ns["cards"].get("grave", {})
    assert res[0]["binding"]["outputs"][0]["code"] == 20455229


def test_hopt_effect_use_and_attack_ss_restriction():
    info = RS.effect_use_info({"desc": 584340912}, 36521307)
    key = info["hopt_key"]
    assert key == "36521307:584340912"
    st = PS.initial_state({"deck": [], "hand": [], "extra": []})
    edge = {"inputs_detail": [], "outputs_detail": [], "bindings": [],
            "consumes_detail": [{"kind": "effect_use", "key": key,
                                 "consume": True}], "restrictions": []}
    assert PA.apply_edge(edge, st)
    st2 = PS.copy_state(st)
    st2["used_effects"] = [key]
    assert PA.apply_edge(edge, st2) == []
    st3 = PS.initial_state({"deck": [], "hand": [], "extra": []})
    st3["restrictions"] = [{"kind": "special_summon_restriction",
                            "allowed_race": "CYBERSE"}]
    out = {"kind": "card", "code": 69000999, "zone": "mzone", "count": 1,
           "var": "o0", "race": "DRAGON", "is_extra": True,
           "patterns": ["extra_deck_monster"]}
    e2 = {"inputs_detail": [], "consumes_detail": [],
          "outputs_detail": [out], "bindings": [], "restrictions": []}
    assert PA.apply_edge(e2, st3) == []
    out2 = dict(out, race="CYBERSE")
    e3 = {"inputs_detail": [], "consumes_detail": [],
          "outputs_detail": [out2], "bindings": [], "restrictions": []}
    assert len(PA.apply_edge(e3, st3)) == 1


def test_signature_distinguishes_resources_and_wrong_merge():
    ops = [{"prompt": "SELECT_IDLECMD", "type": "activate", "code": 1}]
    base = {"A": {"activations": []}, "P": [], "O": [], "R": [],
            "C": [{"kind": "card", "code": 1, "zone": "hand",
                   "count": 1, "consume": True}]}
    sig1 = EXT.tactic_signature(ops, base)
    r = dict(base, R=[{"kind": "attack_limit", "value": "one_attacker"}])
    sig2 = EXT.tactic_signature(ops, r)
    assert sig1 != sig2
    p = dict(base, P=[{"kind": "generic_card", "zone": "hand",
                       "patterns": ["monster"], "count": 1,
                       "consume": False}])
    assert EXT.tactic_signature(ops, p) != sig1
    db = {"tactics": []}
    t1 = {"sig": "s", "support": [{"tag": "a", "win": False}],
          "n_sources": 1, "n_win_sources": 0, "n_fail_sources": 1,
          "windows": [[1, 2]]}
    t2 = {"sig": "s", "support": [{"tag": "b", "win": True}],
          "n_sources": 1, "n_win_sources": 1, "n_fail_sources": 0,
          "windows": [[3, 4]]}
    EXT.merge_into(db, [t1])
    assert EXT.merge_into(db, [t2]) == 0
    cur = db["tactics"][0]
    assert cur["n_sources"] == 2 and cur["n_win_sources"] == 1
    assert cur["n_fail_sources"] == 1
    assert {s["tag"] for s in cur["support"]} == {"a", "b"}


def test_conservation_and_third_deck_integrity():
    bal = {"C": [{"kind": "card", "count": 1}],
           "O": [{"kind": "card", "count": 1}]}
    assert GR.conservation(bal)["balanced"] is True
    un = {"C": [{"kind": "card", "count": 2}],
          "O": [{"kind": "card", "count": 1}]}
    assert GR.conservation(un)["balanced"] is False
    deck = ROOT / "experiments/circular_v2/r22/decks/hero_third.ydk"
    yd = decks.parse_ydk(str(deck))
    assert len(yd["main"]) == 40 and len(yd["extra"]) == 15
    from experiments.circular_v2.r22 import card_meta as CM
    assert sum(1 for c in yd["extra"] if CM.type_flags(c)["fusion"]) >= 1
    assert EX  # executor module import check
