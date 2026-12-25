"""Freeze R24 acceptance inputs/expectations with sha256 manifest."""
import hashlib
import json
import time
from datetime import datetime, timezone

from . import paths
from . import virtual_base as VB
from . import virtual_scenarios as VS

SCHEMA = "r24_frozen_acceptance_v1"
SEEDS = {"real_hands": 20261225, "probability_draws": 7,
         "probability_sampler_check": 7, "interference_seed": 7}
SCOPE = {
    "abstract": "5-card hand joint solver over virtual cards + real decks "
                "(depth/budget bounded, V0 evidence)",
    "engine": "read-only ocgcore probes for single-card/line verification; "
              "replays of abstract-positive hands",
    "not_targeted": ["win rate", "full 40-card deck building", "battle AI",
                     "MCTS/NN/GA", "old scorer weights"],
    "acceptance_isolation": "frozen inputs/expectations are not read by the "
                            "solver or conflict/counterfactual analyses"}
KNOWN_LINES = [
    {"deck": "zhanji", "card": 36521307, "name": "斩机 圆武",
     "line": "activate 圆武 -> send 西格玛 -> 圆武 on field -> revive 西格玛 "
             "-> search 超阶乘", "engine_level": "V5",
     "evidence": "engine_validation_r24.json / replays"},
    {"deck": "yaosheng", "card": 13597785, "name": "耀圣之花诗 卢西娜",
     "line": "activate/spsummon 卢西娜 -> search -> field effect",
     "engine_level": "V5", "evidence": "engine_validation_r24.json / replays"},
    {"deck": "zhanji", "card": 17946349, "name": "斩机 径武",
     "line": "normal_summon 径武", "engine_level": "V5",
     "evidence": "replays/zhanji_deterministic_starter.json"},
]
FORBIDDEN_LINES = []
ASSERTION_BASIS = {
    "virtual": "independent exhaustive toy oracle (toy.py) signature match",
    "real": "engine_validation_r24 probes (17) + negative controls (3) + "
            "real ocgcore replay (engine_replay_r24)",
    "pruning": "prune_validate.py counterexample search",
}


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def build_spec():
    ev = paths.read_json(paths.OUT / "engine_validation_r24.json") or {}
    probes = [{"label": p.get("label"), "card": p.get("card"),
               "target_level": p.get("target_level"),
               "expect_label": p.get("expect_label")}
              for p in ev.get("probes") or ()]
    negs = [{"label": p.get("label"), "card": p.get("card"),
             "expect": p.get("expect_label")}
            for p in ev.get("negative_controls") or ()]
    return {
        "schema": SCHEMA, "scope": SCOPE, "seeds": SEEDS,
        "virtual_cards": dict(VB.CIDS),
        "virtual_scenarios": VS.scenarios(),
        "user_hand_specs": VS.USER_HAND_SPECS,
        "real_decks": {
            "focus": ["zhanji", "yaosheng"],
            "other": ["hero", "icebarrier_built", "fiendsmith", "labrynth",
                      "floowandereeze_built", "dogmatika", "vs"],
            "natural_samples": {"zhanji": 100, "yaosheng": 100,
                                "other_each": 20},
            "seed": 20261225,
            "specified_categories": [
                "deterministic_starter", "multiple_starters",
                "duplicate_starters", "multiple_ns_starters",
                "pseudo_one_card_diff_cost", "deck_targets_in_hand",
                "multiple_handtraps", "no_starter_but_combo"],
            "counterfactual_categories": ["deterministic_starter",
                                          "multiple_starters",
                                          "duplicate_starters",
                                          "no_starter_but_combo"]},
        "engine_probes": probes, "engine_negative_controls": negs,
        "known_legal_lines": KNOWN_LINES,
        "forbidden_lines": FORBIDDEN_LINES,
        "assertion_basis": ASSERTION_BASIS,
    }


def _file_list():
    names = ["virtual_base.py", "virtual_reg_a.py", "virtual_reg_b.py",
             "virtual_cards.py", "virtual_scenarios.py", "toy_cards.py",
             "toy_state.py", "toy_ops.py", "toy_apply.py", "toy.py",
             "probe_data.py", "probe_a.py", "probe_b.py", "probe_neg.py",
             "real_hands.py", "real_hands_util.py", "probability.py",
             "probability_base.py", "interference.py", "virtual_experiments.py"]
    return [paths.R24 / n for n in names]


def run():
    paths.ensure(paths.FROZEN)
    spec = build_spec()
    spec["frozen_at"] = datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    spec_path = paths.FROZEN / "acceptance_spec.json"
    paths.write_json(spec_path, spec)
    manifest = {"schema": SCHEMA + "_manifest",
                "spec": {"path": paths.rel(spec_path),
                         "sha256": _sha(spec_path)},
                "sources": [{"path": paths.rel(p), "sha256": _sha(p)}
                            for p in _file_list() if p.exists()],
                "results_frozen": []}
    for name in ("engine_validation_r24.json", "virtual_experiments_r24.json",
                 "user_hands_r24.json", "real_hands_r24.json",
                 "hand_probability_r24.json", "interference_r24.json",
                 "r231_corrections.json", "frozen_r231_manifest.json"):
        p = paths.OUT / name
        if p.exists():
            manifest["results_frozen"].append({"path": paths.rel(p),
                                               "sha256": _sha(p)})
    out = {"schema": SCHEMA + "_run", "spec_sha256": manifest["spec"]["sha256"],
           "n_scenarios": len(spec["virtual_scenarios"]),
           "n_user_hands": len(spec["user_hand_specs"]),
           "n_probes": len(spec["engine_probes"]),
           "n_sources": len(manifest["sources"]),
           "n_results": len(manifest["results_frozen"])}
    paths.write_json(paths.FROZEN / "manifest.json", manifest)
    return out


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False))
