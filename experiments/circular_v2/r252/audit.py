"""Isolation/freeze audit of generic R25.2 solver modules."""
import hashlib
import re
from pathlib import Path

R252 = Path(__file__).resolve().parent
SOLVER_MODULES = (
    "backward.py", "backward_setup.py", "providers.py", "provider_state.py",
    "provider_effects.py", "executor.py", "executor_effect.py", "world.py",
    "order.py", "schema.py", "grant_rule.py", "goals.py", "prompt_match.py",
)
FORBIDDEN_IDS = (
    "88021907", "17946349", "36521307", "27182739", "16360142", "57160136",
    "14025912", "87804365", "85692042", "80965043", "3723262", "30118811",
    "59438930", "12580477", "55144522", "14087893", "24224830", "89631139",
    "69610924",
)
FORBIDDEN_TEXT = (
    "拉普拉斯", "径武", "圆武", "斩机", "Mathmech", "Circular", "Diamond",
    "Laplacian", "ROUND251", "LAPLACE_SCRIPT", "ZHANJI_REVERSE", "engine_lab",
    "continuation_replay", "historical",
)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_audit():
    records = []
    all_hits = []
    for name in SOLVER_MODULES:
        path = R252 / name
        text = path.read_text(encoding="utf-8")
        hits = []
        for lit in FORBIDDEN_IDS:
            if re.search(rf"(?<![0-9]){lit}(?![0-9])", text):
                hits.append({"kind": "id", "value": lit})
        for lit in FORBIDDEN_TEXT:
            if lit in text:
                hits.append({"kind": "text", "value": lit})
        records.append({"file": name, "sha256": _sha(path),
                        "lines": len(text.splitlines()), "hits": hits})
        all_hits.extend({"file": name, **h} for h in hits)
    return {
        "schema": "r252_freeze_audit_v1",
        "solver_modules": list(SOLVER_MODULES),
        "files": records,
        "hits": all_hits,
        "isolated": not all_hits,
        "checker_inputs": "card identity/metadata/Lua and parsed procedures only",
        "freeze_manifest_sha256": hashlib.sha256(
            "\n".join(f"{r['file']}:{r['sha256']}" for r in records)
            .encode("utf-8")).hexdigest(),
    }


if __name__ == "__main__":
    import json

    from .runner_util import save_json

    res = run_audit()
    save_json("results_audit.json", res)
    print(json.dumps(res, ensure_ascii=False, indent=1))
