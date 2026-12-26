"""Orchestrate generation of all R25.10 Chinese reports and guide."""
import json
from pathlib import Path

from . import paths as P, report_combos as RC, report_main as RM
from . import report_perf as RP, report_r259 as R259, report_target as RT
from . import report_guide as RG
from .report_utils import load, write


def build_all(out_dir=None, target=98567237):
    if out_dir is not None:
        P.OUT = Path(out_dir)
    vr = load("verified_routes.json", [])
    exp = load("experiments.json", {})
    an = load("analysis.json", {})
    nec = load("necessity.json", {})
    gr = load("growth.json", {})
    perf = load("perf.json", {})
    inter = load("interference.json", {})
    gen = load("generality.json", {})
    nov = load("novelty.json", {})
    fr = load("freeze.json", {})
    disc = load("discover_%d.json" % target, {})
    replay = load("replay_check.json", {})
    write("ROUND2510_REPORT.md", RM.compose(vr, exp, an, nec, gr, perf, inter,
                                           gen, nov, fr))
    write("R259_CORRECTIONS.md", R259.TEXT)
    RT.build(exp)
    write("DISCOVERED_COMBOS.md", RC.discovered_combos(exp, vr))
    write("PACKAGE_GROWTH.md", RC.growth(gr, an, exp, inter))
    write("CARD_NECESSITY.md", RC.necessity(nec, an))
    RP.build(vr, exp, inter, perf, disc, replay, gen)
    write("DECK_GUIDE.md", RG.compose(vr, exp, an, nec, inter))
    idx = {
        "target": target,
        "files": ["ROUND2510_REPORT.md", "R259_CORRECTIONS.md",
                  "TARGET_SEMANTICS.md", "RECURSIVE_DISCOVERY.md",
                  "DISCOVERED_COMBOS.md", "PACKAGE_GROWTH.md",
                  "CARD_NECESSITY.md", "ENGINE_VALIDATION.md",
                  "SEARCH_PERFORMANCE.md", "DECK_GUIDE.md"],
        "json": sorted(p.name for p in P.OUT.glob("*.json")),
        "n_verified_routes": len(vr),
        "verified_route_ids": [r["route_id"] for r in vr],
        "freeze_hash": fr.get("freeze_hash"),
    }
    P.write_json(P.OUT / "reports_index.json", idx)
    return idx
