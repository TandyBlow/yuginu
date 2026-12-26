"""Freeze manifest of code and result artifacts (cache excluded)."""
import hashlib
import json
import time

from experiments.circular_v2.r25112 import paths as P

RESULT_FILES = (
    "ROUND25112_REPORT.md", "R25111_CORRECTIONS.md", "FOUR_CARD_GRID.csv",
    "TERMINAL_COVERAGE.md", "COPY_CONTRIBUTION.md", "ENGINE_VALIDATION.md",
    "FIENDSMITH_PLAYER_GUIDE_ZH.md", "identity_audit.json",
    "count_enumeration_summary.json", "engine_verification_summary.json",
    "engine_verification_summary_A.json",
    "engine_verification_summary_B.json",
    "engine_verified_routes.json", "probe_caesar.json",
    "probe_desirae.json", "probe_desirae_grave.json", "probe_rex.json",
    "probe_lacrima.json", "p0_single_starts.json", "budget_sweep.json",
    "budget_sweep.csv", "non_dominated.csv", "copy_contribution.json",
    "copy_contribution.csv", "replacement_identity.json",
    "replacement_identity.csv", "replacement_summary.csv",
    "bounds_mass.json", "bounds_mass.csv", "filler_consistency.json",
    "run_all_manifest.json")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run():
    P.utf8_stdio()
    P.ensure()
    out = {"generated_epoch": int(time.time()),
           "result_dir": str(P.OUT.relative_to(P.V2.parents[1])),
           "code_dir": str((P.V2 / "r25112").relative_to(P.V2.parents[1])),
           "results": {}, "code": {},
           "cache_note": "r25112_results/cache/ is rebuildable and excluded "
                         "from version control; rebuild with run_all",
           "rebuild_commands": [
               "python -m experiments.circular_v2.r25112.run_all",
               "python -m experiments.circular_v2.r25112.enumerate_counts",
               "python -m experiments.circular_v2.r25112.verify",
               "python -m experiments.circular_v2.r25112.explain --counts 1,1,1,1"]}
    for name in RESULT_FILES:
        p = P.OUT / name
        if p.exists():
            out["results"][name] = {"size": p.stat().st_size,
                                    "sha256": sha256(p)}
        else:
            out["results"][name] = {"missing": True}
    for p in sorted((P.V2 / "r25112").glob("*.py")):
        out["code"][p.name] = {"size": p.stat().st_size,
                               "lines": len(p.read_text(encoding="utf-8")
                                             .splitlines()),
                               "sha256": sha256(p)}
    P.write_json("FREEZE_MANIFEST.json", out)
    return out


if __name__ == "__main__":
    r = run()
    print("manifest results", len(r["results"]), "code", len(r["code"]))
