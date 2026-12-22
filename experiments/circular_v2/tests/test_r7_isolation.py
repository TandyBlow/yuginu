"""Static/artifact isolation checks for R7 sections A-B-C-D."""
import unittest
from pathlib import Path

R7 = Path(__file__).resolve().parents[1] / "r7"
GENERIC = ("plan_guide.py", "plan_guide_match.py", "plan_guide_parse.py",
           "plan_ops.py", "plan_effects.py", "plan_state.py",
           "symbolic_planner.py", "auto_targets.py")
A_FILES = ("experiment_a.py", "auto_targets.py")
B_FILES = ("experiment_b.py",)
D_FILES = ("templates_r7.py", "template_variations.py",
           "template_match.py", "template_preconditions.py")
FORBIDDEN_ABC = ("load_replay", "r7_lucina_replay", "route_checkpoints",
                 "route_replay", "route_diag", "space_measure",
                 "template_variations", "templates_r7")
ROUTE_CODES = ("50954680", "84815190", "56651978", "64491754", "24092792",
               "59581480", "13597785", "12375297", "42302563")


def _read(name):
    return (R7 / name).read_text(encoding="utf-8")


class TestR7Isolation(unittest.TestCase):
    def test_generic_search_has_no_card_special_cases(self):
        for name in GENERIC:
            text = _read(name)
            for code in ROUTE_CODES:
                self.assertNotIn(code, text, f"{name} contains {code}")

    def test_a_and_b_do_not_import_c_route_or_templates(self):
        for name in A_FILES + B_FILES:
            text = _read(name)
            for token in FORBIDDEN_ABC:
                self.assertNotIn(token, text, f"{name} references {token}")

    def test_d_does_not_read_player_route_or_c_correct_order(self):
        for name in D_FILES:
            text = _read(name)
            for token in ("load_replay", "r7_lucina_replay", "route_replay",
                          "route_checkpoints", "ROUTE_CODES"):
                self.assertNotIn(token, text, f"{name} references {token}")

    def test_expected_artifact_directories_are_separate(self):
        results = R7.parent / "r7_results"
        self.assertTrue(results.exists())
        expected = {
            "A": ("auto_targets.json", "independent_search.json"),
            "B": ("plan_search.json", "experiments_b.json"),
            "C": ("route_replay_candidate.json", "route_diag_default_300.json"),
            "D": ("templates.json", "template_variations.json"),
        }
        for sub, names in expected.items():
            for name in names:
                path = results / sub / name
                self.assertTrue(path.exists(), str(path))
                self.assertGreater(path.stat().st_size, 0, str(path))

    def test_route_diag_artifact_records_required_columns(self):
        import json
        path = (R7.parent / "r7_results" / "C" /
                "route_diag_default_300.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data["results"]["dfs"]["rows"]
        self.assertEqual(len(rows), 59)
        for row in rows:
            for key in ("semantic_step", "prompt", "filtered_count",
                        "rank_ordered", "visited", "pruned_by_search",
                        "first_visit_node", "nodes_before_correct_action",
                        "failure_reason"):
                self.assertIn(key, row)


if __name__ == "__main__":
    unittest.main()
