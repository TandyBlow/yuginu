"""Write the frozen R13 solver manifest (hashes, configs, isolation scan)."""
import hashlib
from pathlib import Path

from .common import R13_DIR, OUT, write_json
from .planner import DEFAULT_CFG
from .exp_util import base_cfg, SEED, WITCH

CORE = [
    "schema.py", "schema_parts.py", "builders.py", "builder_helpers.py",
    "reqs.py", "targets.py", "targets_place.py", "targets_ctrl.py",
    "chain.py", "events.py", "util_lists.py", "planner.py", "finalize.py",
    "explain.py", "naming.py", "cegar.py", "common.py", "engine_spec.py",
    "engine_driver.py", "engine_policy.py", "engine_policy_moves.py",
    "engine_labels.py", "engine_verify.py", "engine_levels.py",
    "engine_effect_check.py",
]
FROZEN_IDS = ["36458063", "78700060", "7672244", "423585", "263926",
              "79473793", "47297616", "65240384", "14087893",
              "31036355", "41420027", "29762407"]
BANNED = ["verify_cases", "verify_common", "verify_scenarios",
          "r12_results", "engine_verification"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build():
    files = {}
    hits = []
    for name in CORE:
        p = R13_DIR / name
        src = p.read_text(encoding="utf-8")
        files[name] = {"sha256": sha(p), "lines": len(src.splitlines())}
        for cid in FROZEN_IDS:
            if cid in src:
                hits.append({"file": name, "card_id": cid})
        for tok in BANNED:
            if tok in src:
                hits.append({"file": name, "token": tok})
    cfg = {k: (sorted(v) if isinstance(v, set) else
               tuple(v) if callable(v) else v)
           for k, v in DEFAULT_CFG.items()}
    return {
        "frozen_date": "2026-12-23",
        "seed": SEED, "primary_target": WITCH,
        "solver_files": files,
        "default_cfg": cfg,
        "group_cfgs": {
            g: {k: (sorted(v) if isinstance(v, set) else v)
                for k, v in base_cfg(g).items() if k != "cegar_rules"}
            for g in ("A", "B", "B_our_only", "C", "D")},
        "isolation_scan": {
            "forbidden_ids": FROZEN_IDS, "banned_tokens": BANNED,
            "hits": hits, "clean": not hits},
    }


def main():
    m = build()
    write_json(OUT / "freeze.json", m)
    print("frozen files:", len(m["solver_files"]),
          "isolation clean:", m["isolation_scan"]["clean"])


if __name__ == "__main__":
    main()
