"""Static isolation checks for generic independent R8 search modules."""
import re
from pathlib import Path

from .core import HERE

GENERIC_MODULES = (
    "actions.py", "actions_effects.py", "actions_extra.py",
    "actions_link.py", "effect_common.py", "effect_parse.py",
    "effect_support.py", "executor.py", "executor_base.py",
    "executor_run.py", "executor_select.py", "filter_consts.py",
    "filter_parse.py", "filters.py", "goalcheck.py", "guide.py",
    "guide_match.py", "heuristic_ops.py", "heuristics.py", "locks.py",
    "lua_raw.py", "lua_v2.py", "material_combos.py", "mix_rules.py",
    "planner.py", "procedure.py", "repair.py", "runner.py",
    "semantics.py", "semantics_merge.py", "state.py", "state_util.py",
    "targets.py", "v2_text.py", "tactics.py",
    "tactics_deps.py", "migration.py", "migration_exec.py",
    "migration_cont.py",
)
FORBIDDEN_READ_RE = re.compile(
    r"r6_acceptance|r7_lucina_replay|r7_results|cases\.json|lucina")
CARD_NAME_RE = re.compile(r"[一-鿿]{2,}")


def read_module(name, root=None):
    return (Path(root or HERE) / name).read_text(encoding="utf-8")


def scan_tokens(tokens, modules=GENERIC_MODULES, root=None):
    hits = []
    for name in modules:
        text = read_module(name, root)
        for tok in tokens:
            t = str(tok)
            if re.search(r"(?<!\d)" + re.escape(t) + r"(?!\d)", text):
                hits.append({"module": name, "token": t})
    return hits


def scan_acceptance_reads(modules=GENERIC_MODULES, root=None):
    hits = []
    for name in modules:
        text = read_module(name, root)
        for m in FORBIDDEN_READ_RE.finditer(text):
            hits.append({"module": name, "match": m.group(0)})
    return hits


def scan_card_names(modules=GENERIC_MODULES, root=None):
    hits = []
    for name in modules:
        for line_no, line in enumerate(
                read_module(name, root).splitlines(), 1):
            if CARD_NAME_RE.search(line):
                hits.append({"module": name, "line": line_no})
    return hits


def isolation_report(forbidden_codes=(), root=None):
    codes = [str(int(c)) for c in forbidden_codes]
    reads = scan_acceptance_reads(root=root)
    tokens = scan_tokens(codes, root=root)
    names = scan_card_names(root=root)
    return {
        "modules": list(GENERIC_MODULES),
        "acceptance_reads": reads,
        "card_code_hits": tokens,
        "cjk_name_hits": names,
        "isolated": not (reads or tokens or names),
    }
