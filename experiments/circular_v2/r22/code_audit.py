"""Static audit of R22 code for hidden historical or card-specific shortcuts."""
import ast
import json
import re
from pathlib import Path

from . import card_meta as CM
from . import decks_map as DM
from . import paths
from ..r16 import decks as DK

CARD_ID_RE = re.compile(r"\b\d{5,9}\b")
HIST_RE = re.compile(
    r"circular_v2/(r(?:[7-9]|1[0-9]|2[01])(?=/|_)|manuals|r4_known_routes)")
ALLOWED_HIST = {"paths.py", "coldstart.py", "evaluate.py",
                "audit_r21_stats.py", "code_audit.py"}
ALLOWED_CARD_LITERALS = {"card_meta.py", "attack_counterexample.py",
                         "equivalence.py", "openings.py", "code_audit.py",
                         "tests"}


def _deck_names():
    names = set()
    for tag in DM.DECKS:
        yd = DK.parse_ydk(str(DM.DECKS[tag]["deck"]))
        for c in (yd.get("main") or []) + (yd.get("extra") or []):
            nm = CM.name(c)
            if nm and len(nm) >= 3:
                names.add(nm)
    return sorted(names)


def _audit_file(path, card_names):
    src = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [{"file": path.name, "line": e.lineno, "kind": "syntax_error",
                 "detail": str(e)}]
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
            mod = getattr(node, "module", "") or ""
            if HIST_RE.search(mod) or re.search(r"circular_v2\.r(1[89]|2[01])",
                                                 mod):
                findings.append({
                    "file": path.name, "line": node.lineno,
                    "kind": "historical_import", "detail": mod})
        if isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, int) and 100000 <= v <= 999999999:
                findings.append({
                    "file": path.name, "line": node.lineno,
                    "kind": "card_id_literal", "detail": v})
            if isinstance(v, str):
                if HIST_RE.search(v):
                    findings.append({
                        "file": path.name, "line": node.lineno,
                        "kind": "historical_path_string", "detail": v[:120]})
                for nm in card_names:
                    if nm in v:
                        findings.append({
                            "file": path.name, "line": node.lineno,
                            "kind": "deck_card_name_literal",
                            "detail": nm})
                if len(CARD_ID_RE.findall(v)) and not re.search(
                        r"seed|id|code|sha|[0-9a-f]{16,}", v, re.I):
                    if re.search(r"^(activate|select):.*->", v) or \
                            v.count("activate:") >= 2:
                        findings.append({
                            "file": path.name, "line": node.lineno,
                            "kind": "fixed_sequence_literal",
                            "detail": v[:120]})
    # duplicate findings per file/line/kind/detail
    uniq = []
    seen = set()
    for f in findings:
        k = (f["file"], f["line"], f["kind"], str(f["detail"]))
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    return uniq


def run_audit():
    card_names = _deck_names()
    files = sorted(Path(__file__).resolve().parent.glob("*.py"))
    all_findings = []
    file_counts = {}
    for f in files:
        fs = _audit_file(f, card_names)
        file_counts[f.name] = len(fs)
        for x in fs:
            x["allowed_context"] = (
                (x["kind"] in ("historical_path_string", "historical_import")
                 and f.name in ALLOWED_HIST) or
                (x["kind"] == "card_id_literal"
                 and f.name in ALLOWED_CARD_LITERALS))
        all_findings.extend(fs)
    violations = [x for x in all_findings if not x["allowed_context"]]
    # r18/r16 modified files: only attack_rules should contain engine codes
    attack = paths.ROOT / "experiments/circular_v2/attack_rules.py"
    attack_findings = []
    if attack.exists():
        attack_findings = _audit_file(attack, card_names)
    out = {
        "scope": "experiments/circular_v2/r22/*.py + attack_rules.py",
        "files_scanned": [f.name for f in files],
        "n_findings": len(all_findings),
        "n_allowed_context": len(all_findings) - len(violations),
        "n_violations": len(violations),
        "violations": violations[:100],
        "allowed": [x for x in all_findings if x["allowed_context"]][:100],
        "attack_rules_findings": attack_findings,
        "checks": [
            "card ID integer/string literals in r22 code",
            "deck card name literals in r22 strings",
            "imports/paths into historical R7-R21/result directories",
            "explicit activate/select label sequence literals",
        ],
        "notes": ("paths.py/evaluate.py/coldstart.py/audit_r21_stats.py "
                  "reference frozen R21 results only for baselines/statistics "
                  "audit or to forbid them; discovery/planner/executor "
                  "modules do not read historical routes or card-name "
                  "special cases. Seed numbers in decks_map/tests are "
                  "experiment split configuration, not fixed routes."),
    }
    paths.write_json(paths.OUT / "code_audit.json", out)
    return out
