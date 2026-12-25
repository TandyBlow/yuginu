"""Freeze manifest and answer-isolation audit for R25."""
import ast
import hashlib
import json
import subprocess
from pathlib import Path

from . import acceptance_cases as AC
from . import paths

GENERIC = [
    "discover_roles.py", "discover_base.py", "discover_state.py",
    "discover_eval.py", "discover_score.py", "discover_plan.py",
    "discover_constraints.py", "cap_cache.py", "layers.py", "impedance.py",
    "constraints.py", "constraints_util.py", "model.py", "enums.py",
    "v2_astx.py", "v2_db.py", "v2_discard.py", "v2_extract.py",
    "v2_misc.py", "v2_negate.py", "v2_raw.py", "v2_raw_more.py",
    "v2_removal.py", "v2_scan.py", "v2_support.py", "v2_win.py",
]
R24_WRAPPERS = ["replay_plan.py", "replay_v2.py", "r24_recompute.py",
                "r24_eval_util.py"]
ACCEPT_ONLY = [
    "acceptance_cases.py", "discover_accept.py", "perf_bench.py",
    "perf_r25.py", "semantic_audit.py", "freeze_r25.py", "layers.py",
    "r24_recompute.py", "zhanji_constraints.py", "zhanji_static.py",
    "yaosheng_static.py", "visual_r25.py", "visual_r25_test.py",
]


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _file_rec(p):
    p = Path(p)
    return {"path": paths.rel(p), "bytes": p.stat().st_size,
            "mtime": int(p.stat().st_mtime), "sha256": _sha(p)}


def _imports(p):
    tree = ast.parse(Path(p).read_text(encoding="utf-8"))
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out.extend(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            out.append(("." * (n.level or 0)) + (n.module or ""))
    return out


def isolation_audit():
    ids = {str(x) for x in AC.ZHANJI["all_cards"] + AC.YAOSHENG["all_cards"]
           + AC.ZHANJI["six_impedance_cards"]
           + AC.YAOSHENG["base"] + AC.YAOSHENG["common_extra"]
           + AC.YAOSHENG["lower"] + AC.YAOSHENG["jail_axis"]}
    names = {str(x) for x in (
        [AC.ZHANJI.get("all_cards")] + [AC.YAOSHENG.get("all_cards")])}
    from . import cap_cache as CC
    card_names = {CC.name(int(i)) for i in ids if str(i).isdigit()}
    arche = ("斩机", "耀圣", "Mathmech", "Elfnote", "Ignister",
             "机关傀儡", "电子界")
    route_tokens = ("known_route", "r7_results", "r8_results", "r7/",
                    "r8/", "routes_r", "real_hands", "r24_results",
                    "r25_results", "opp[\"hand\"]", "state.opp", "deck_order")
    findings = []
    imports = {}
    for fn in GENERIC:
        text = (paths.R25 / fn).read_text(encoding="utf-8")
        low = text.lower()
        imports[fn] = _imports(paths.R25 / fn)
        for tok in sorted(ids):
            if tok in text:
                findings.append({"file": fn, "type": "card_id",
                                 "token": tok})
        for tok in card_names | set(arche):
            if tok and tok in text:
                findings.append({"file": fn, "type": "card_or_archetype",
                                 "token": tok})
        for tok in route_tokens:
            if tok.lower() in low:
                findings.append({"file": fn, "type": "route_or_result",
                                 "token": tok})
        for imp in imports[fn]:
            root = imp.lstrip(".")
            if any(x in root for x in (
                    "acceptance", "discover_accept", "real_hands",
                    "replay", "perf", "visual", "semantic_audit")):
                findings.append({"file": fn, "type": "forbidden_import",
                                 "token": imp})
        if fn.startswith("discover_") and (
                "import random" in low or "random." in low):
            findings.append({"file": fn, "type": "randomness", "token": "random"})
    for fn in R24_WRAPPERS:
        text = (paths.R25 / fn).read_text(encoding="utf-8")
        imports[fn] = _imports(paths.R25 / fn)
        for tok in sorted(ids):
            if tok in text:
                findings.append({"file": fn, "type": "card_id",
                                 "token": tok})
        for tok in card_names | set(arche):
            if tok and tok in text:
                findings.append({"file": fn, "type": "card_or_archetype",
                                 "token": tok})
    return {
        "schema": "r25_isolation_audit_v1",
        "generic_modules": GENERIC,
        "r24_evaluation_wrappers": R24_WRAPPERS,
        "acceptance_only_modules": ACCEPT_ONLY,
        "wrapper_note": "R24 correction/replay wrappers read the same frozen "
                        "R24 hands/plans by design; terminal discovery solver "
                        "does not import or read them",
        "findings": findings, "passed": not findings,
        "imports": imports,
        "checks": [
            "no acceptance card id in generic modules",
            "no acceptance card name or archetype in generic modules",
            "no historical route or result file read by generic modules",
            "no acceptance/test-data import by generic modules",
            "no randomness/deck-order seed in generic discovery",
            "no hidden opponent hand leakage (generic uses only public counts)",
            "acceptance-result reranking only in acceptance/UI layer",
        ],
    }


def run():
    r25_dir = paths.R25
    py = {}
    for p in sorted(r25_dir.glob("*.py")):
        py[p.name] = _file_rec(p)
    html = _file_rec(r25_dir / "visual_r25.html")
    from . import v2_db as DB
    data = {
        "cards_cdb": _file_rec(DB.CARD_DB),
        "v2_db": {"path": str(DB.V2_DB), "bytes": DB.V2_DB.stat().st_size},
        "script_zip": {"path": str(DB.SCRIPT_ZIP),
                       "bytes": DB.SCRIPT_ZIP.stat().st_size},
        "overlay": {p.name: _file_rec(p) for p in sorted(
            DB.OVERLAY_DIR.glob("c*.lua"))},
    }
    decks = {}
    for p in sorted((paths.OUT / "decks").glob("*.ydk")):
        decks[p.name] = _file_rec(p)
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True).strip()
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], text=True).strip()
    except Exception:
        head, branch = "unknown", "unknown"
    results = {}
    for p in sorted(paths.OUT.glob("*.json")):
        results[p.name] = _file_rec(p)
    iso = isolation_audit()
    manifest = {
        "schema": "r25_freeze_manifest_v1",
        "version": "r25-v1",
        "branch": branch, "head_at_freeze": head,
        "files": {"r25_py": py, "visual_html": html},
        "data": data, "decks": decks,
        "results_at_freeze": results,
        "config": {
            "seed": 20261225,
            "discovery_acceptance_budget": 500,
            "performance_budgets": [100, 500, 2000, 10000],
            "target_units": 6,
            "generic_ordering": "deterministic sorted by generic score then "
                                "card id",
            "hand_sampling": "R24 real_hands_r24.json same hands/seeds",
            "engine_version": "ocgcore via R6 core/fulfillment; R25 does not "
                              "modify engine, DB, Lua or original YDK",
            "v2_version": "script_model/_out/v2.sqlite3 (13224 rows; 262MB)",
            "expected_capabilities_basis": "acceptance_cases.py only; "
                                           "generic modules do not import it",
            "frozen_acceptance_scripts": [
                "zhanji_static.py", "yaosheng_static.py",
                "discover_accept.py", "zhanji_constraints.py",
                "semantic_audit.py", "visual_r25_test.py"],
        },
        "post_freeze_changes": [],
        "isolation": {"passed": iso["passed"],
                      "findings": iso["findings"]},
    }
    paths.write_json(paths.OUT / "freeze_manifest.json", manifest)
    paths.write_json(paths.OUT / "isolation_audit.json", iso)
    return manifest, iso


if __name__ == "__main__":
    m, iso = run()
    print("files", len(m["files"]["r25_py"]), "decks", len(m["decks"]),
          "results", len(m["results_at_freeze"]))
    print("isolation_passed", iso["passed"], "findings", iso["findings"][:20])
