"""Freeze manifest for R25.5 acceptance runs."""
import time

from . import paths as P


def _file_metrics():
    files = []
    for p in sorted(P.R255.glob("*.py")):
        files.append({"path": str(p.relative_to(P.ROOT)),
                      "sha256": P.sha256_file(p),
                      "lines": len(p.read_text(encoding="utf-8").splitlines())})
    return files


def build_manifest(extra=None):
    r254_pool = P.R254_OUT / "cross_archetype_pools.json"
    r254_res = P.R254_OUT / "cross_archetype_results.json"
    mech = P.OUT / "mechanism_pool.json"
    rec = {
        "schema": "r255_freeze_manifest_v1",
        "code_files": _file_metrics(),
        "code_bundle_sha256": P.canonical_sha(_file_metrics()),
        "inputs": {
            "r254_pools_sha256": P.sha256_file(r254_pool)
            if r254_pool.exists() else None,
            "r254_results_sha256": P.sha256_file(r254_res)
            if r254_res.exists() else None,
            "mechanism_pool_sha256": P.sha256_file(mech)
            if mech.exists() else None,
            "card_db_sha256": P.sha256_file(P.CARD_DB)
            if P.CARD_DB.exists() else None,
        },
        "seed": 255,
        "hand_size": 5,
        "main_size": 40,
        "extra_max": 15,
        "max_copies": 3,
        "discovery_rules_version": "r255_semantics_v1",
        "verification_rules": {
            "engine": "real ocgcore via r252.engine_exec",
            "engine_verified_requires": [
                "replay.ok", "unclosed_steps==0", "unclosed_opp==0",
                "no core_errors", "all checks true",
                "expected zone/event/chain evidence"],
            "t4_requires_full_sequence_execution": True,
            "t6_requires_counterfactual_component_removal_failure": True,
            "budget_exhaustion_not_counted_as_failure": True,
            "unattempted_not_counted_as_failure": True,
        },
        "acceptance_modes": {
            "A_known_replay": "known positive tactics replayed via generic engine verifier; not counted in B/C/D",
            "B_start_card": "specified start card discovery (Foolish, Firefighter)",
            "C_payoff_type": "specified generic payoff type over frozen pools",
            "D_unguided_pool": "no card/tactic specified; candidate pipeline over frozen pools",
        },
        "goals": {
            "payoff_type_examples": ["search", "summon_deck", "revive",
                                     "send_to_grave", "destroy", "draw"],
            "no_single_scalar": True,
        },
        "frozen_at_unix": int(time.time()),
    }
    if extra:
        rec.update(extra)
    return rec
