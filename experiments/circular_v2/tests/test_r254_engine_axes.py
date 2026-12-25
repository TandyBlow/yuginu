from experiments.circular_v2.r254 import compat as CP, engine_cases as EC
from experiments.circular_v2.r254 import extract as EX, paths as P


def test_engine_cases_all_pass():
    cases = EC.run_all()
    assert len(cases) >= 10
    bad = [c["id"] for c in cases if not c.get("ok")]
    assert bad == []


def test_extract_components_search_entry_and_extra():
    a = {"id": "x", "cards": [1, 2, 3],
         "meta": {"kind": "search_entry_chain", "searcher": 1,
                  "targets": [2, 3]}}
    comp = EX.extract_axis_components(a)
    assert comp["essential"] == [1]
    assert sorted(comp["substitutable"]) == [2, 3]
    b = {"id": "y", "cards": [4, 5, 6],
         "meta": {"kind": "extra_material_hyperedge", "target": 6,
                  "essential_materials": [4], "substitutable_materials": [5]}}
    comp2 = EX.extract_axis_components(b)
    assert comp2["essential"] == [4, 6]
    assert comp2["substitutable"] == [5]


def test_compat_directional_lock_conflict():
    graph = {"relations": [], "hyperedges": [
        {"kind": "extra_material", "target": 10, "inputs": [1, 2],
         "requirement": {"combinations": [[1, 2]]}}]}
    ax_a = {"id": "a", "cards": [47960073, 10],
            "outputs": {"realized": ["lock"], "conditional": []},
            "meta": {"kind": "extra_material_hyperedge", "target": 10,
                     "essential_materials": [47960073]}}
    ax_b = {"id": "b", "cards": [88021907, 36521307],
            "outputs": {"realized": ["removal"], "conditional": []},
            "meta": {"kind": "solver_xyz_tactic", "target": 88021907,
                     "hands": [{"36521307": 1}]}}
    mat = CP.compatibility_matrix([ax_a, ax_b], graph)
    pair = [p for p in mat["pairs"] if p["a"] == "a" and p["b"] == "b"][0]
    assert pair["relations"]["lock_conflicts"]["present"] is True


def test_saved_results_consistency():
    vs = P.read_json(P.OUT / "vs_axis_report.json")
    assert vs["F1_auto_identification"]["found"] is True
    assert len(vs["F5_copy_table"]["vectors"]) == 16
    assert all(c.get("ok") for c in P.read_json(
        P.OUT / "engine_cases_results.json")["cases"].values())
    b = P.read_json(P.OUT / "boundary_results.json")
    assert b["freeze_sha_ok"] is True
    assert len(b["cases"]) == 26
