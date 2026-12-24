"""R22 extra regressions: causality, fairness, provenance and deliverables."""
import json
from pathlib import Path

from experiments.circular_v2.r22 import code_audit as CA
from experiments.circular_v2.r22 import coldstart as CS
from experiments.circular_v2.r22 import decks_map as DM
from experiments.circular_v2.r22 import evaluate as EV
from experiments.circular_v2.r22 import flow_sim as FS
from experiments.circular_v2.r22 import paths

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/circular_v2/r22_results"


def _load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_causal_dependency_across_steps_not_event_order():
    tokens = {(("mzone"), 100): [{"count": 1, "step": 2}]}
    causal = []
    left = FS._pop_prod(tokens, "mzone", 100, 1, 5, causal)
    assert left == 0
    assert causal == [{"from_step": 2, "to_step": 5, "code": 100,
                       "zone": "mzone", "kind": "consume"}]
    same = []
    tokens[(("hand"), 200)] = [{"count": 1, "step": 7}]
    FS._pop_prod(tokens, "hand", 200, 1, 7, same)
    assert same == []
    assert FS._pop_prod(tokens, "mzone", 101, 1, 8, []) == 1


def test_failed_trajectory_extraction_and_abcd_diet():
    art = _load("failed_trajectory_abcd.json")
    comp = art["comparison"]
    assert comp["union_wins"] is True
    assert comp["win_only_wins"] is False
    assert comp["failure_only_wins"] is False
    assert comp["union_uses_failure_only"] is True
    assert comp["union_must_cross_trajectory"] is True
    union = art["variants"]["union"]
    assert union["verified"] is True
    assert union["provenance"]["n_steps"] == 9
    assert len(union["provenance"]["support_seeds_union"]) >= 4
    assert union["provenance"]["support_seeds_intersection"] == []
    db = _load("db/zhanji_abcd.json")
    assert any((t.get("n_win_sources") or 0) == 0 and
               (t.get("n_fail_sources") or 0) > 0 for t in db["tactics"])
    assert any((t.get("n_win_sources") or 0) > 0 for t in db["tactics"])


def test_historical_forbidding_and_manifest_shape():
    for rel in ("experiments/circular_v2/r7/x.py",
                "experiments/circular_v2/r18_results/a.json",
                "experiments/circular_v2/r20/x",
                "experiments/circular_v2/r21/x",
                "experiments/circular_v2/r22_results/eval.json",
                "experiments/circular_v2/manuals/a.md",
                "experiments/circular_v2/r4_known_routes/x"):
        assert CS._forbidden(rel) is True
    for rel in ("experiments/circular_v2/r22/paths.py",
                "experiments/circular_v2/r22_results_public"):  # prefix-safe
        assert CS._forbidden(rel) is False
    man = CS.write_manifest(str(DM.DECKS["zhanji"]["deck"]))
    assert man["deck_sha256"] == paths.sha_file(DM.DECKS["zhanji"]["deck"])
    assert "cards_cdb" in man["data_sources"]
    assert man["code_hashes"]
    assert man["policy"].startswith("inputs:")


def test_information_fairness_and_frozen_r21_seeds():
    r21 = EV._r21_wins()
    assert ("P0_h1", "zhanji_human") in r21
    assert ("P2_plan", "yaosheng_human") in r21
    assert ("P5_online", "yaosheng_human") in r21
    assert all(0 < s < 100000 for s in
               r21[("P5_online", "yaosheng_human")])
    assert "h1" in EV.METHODS and "r21_p5" in EV.METHODS
    assert "hyper" in EV.METHODS and "repair" in EV.METHODS
    ev = _load("eval_official_all.json")
    assert set(ev["seeds"]) == set(range(14201, 14301))
    defs = ev["definitions"]
    assert "r21_p2" in defs and "hyper" in defs
    for rec in ev["records"][:20]:
        assert rec["seed"] in ev["seeds"]


def test_third_deck_provenance_acceptance_and_audit():
    p = _load("third_deck_provenance.json")
    assert p["counts"]["main"] == 40 and p["counts"]["extra"] == 15
    assert p["source_sha256"] == p["copy_sha256"]
    assert p["copy_sha256"] == paths.sha_file(DM.DECKS["hero"]["deck"])
    a = CA.run_audit()
    assert a["n_violations"] == 0
    assert a["attack_rules_findings"] == []


def test_visualizations_and_chinese_deliverables_exist():
    for tag in ("zhanji", "yaosheng", "hero"):
        f = OUT / f"visual_{tag}.html"
        assert f.exists() and f.stat().st_size > 100000
        txt = f.read_text(encoding="utf-8")
        assert "卡牌邻域" in txt and "资源层级" in txt
        assert "http://" not in txt and "https://" not in txt
    for name in ("ROUND22_REPORT.md", "LOCAL_TACTIC_MODEL.md",
                 "COLD_START_EVALUATION.md", "RESOURCE_GRAPH_REPORT.md",
                 "CROSS_DECK_GENERALIZATION.md", "R22_MANUAL_ZH.md"):
        f = ROOT / "experiments/circular_v2" / name
        assert f.exists() and f.stat().st_size > 1000
    assert (OUT / "zhanji_route_player_zh.md").exists()
    assert (OUT / "replay_seed14003_machine.json").exists()
