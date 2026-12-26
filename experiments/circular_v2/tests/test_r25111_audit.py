"""Regressions for R25.11.1 acceptance freeze and audits."""
import hashlib
import json
from pathlib import Path

from experiments.circular_v2.r25111 import paths as P


def test_acceptance_manifest_hashes_match():
    base = Path("experiments/circular_v2/r25111_acceptance")
    man = json.loads((base / "acceptance_manifest.json")
                     .read_text(encoding="utf-8"))
    for name, rec in man["files"].items():
        got = hashlib.sha256((base / name).read_bytes()).hexdigest()
        assert got == rec["sha256"]


def test_r25111_audits_exist_and_consistent():
    ex = P.read_json("expand_audit.json")
    cap = P.read_json("capability_predicates.json")
    ep = P.read_json("engine_probe.json")
    assert ex and ex["probes"]
    assert cap["n_conditions"] == 185
    assert sum(cap["class_counts"].values()) == 185
    assert ep and ep["failed_runs"] == 11


def test_production_modules_do_not_reference_acceptance_dir():
    root = Path("experiments/circular_v2/r25111")
    for p in root.glob("*.py"):
        if p.name.startswith("reports") or p.name == "run_all.py":
            continue
        txt = p.read_text(encoding="utf-8")
        assert "r25111_acceptance" not in txt
        assert "acceptance_cases" not in txt
