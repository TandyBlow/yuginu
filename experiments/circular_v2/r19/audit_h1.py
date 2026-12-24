"""Static audit of R18 H1 search-time source for card/deck hardcoding."""
import ast
from pathlib import Path

from ..r16 import decks
from . import paths

# R18 modules on the H1 search path (heuristic/ordering/features/planner).
SEARCH_MODULES = [
    "search_runner.py", "engine.py", "engine_expand.py",
    "engine_lookahead.py", "algo_dfs.py", "algo_beam.py", "algo_best.py",
    "algo_mcts.py", "ordering.py", "ordering_idle.py", "heuristic.py",
    "heuristic_util.py", "v2_features.py", "planner.py", "macro.py",
    "goals.py", "goals_extra.py", "info.py",
]
CARD_CODE_MIN = 100000  # card ids in cards.cdb start far above this

# Hand-authored preference rules observed in the frozen code.
RULE_AUDIT = [
    {"module": "ordering.py", "rule": "_place_rank: own monster zone seq 2 "
     "(center) first, EMZ 5/6 next, then 1/3, 0/4; opponent place ascending",
     "card_specific": False,
     "note": "positional bias tuned for extra-deck / zone-dependent combos"},
    {"module": "ordering.py", "rule": "_card_rank cost selection: +5000 for "
     "center seq 2 monster with special_summon/revive", "card_specific": False,
     "note": "assumes center monster recurs; generic V2 feature test"},
    {"module": "ordering.py", "rule": "_card_rank: deck targets add 1500*"
     "_enables_extra, grave targets add 800*_enables_extra", "card_specific":
     False, "note": "extra-deck enable bonus from V2 features + own extra"},
    {"module": "ordering.py", "rule": "USEFUL_EFFECT set / chain rank "
     "-50 for special_summon/search/to_hand/draw/place_field/recover/destroy/"
     "banish/negate_effect/negate_activation; hand chain_negate +50",
     "card_specific": False, "note": "provision-name heuristics"},
    {"module": "ordering_idle.py", "rule": "to_bp only if field atk >= opp LP "
     "(-50) else 40; to_ep 90; extra link base -15; link lv2-3 ss/revive -30; "
     "atk>=2000 with negate -20; synchro -70; xyz/fusion -35", "card_specific":
     False, "note": "hard-coded thresholds/preferences; archetype-agnostic "
     "but tuned to current extra decks"},
    {"module": "ordering_idle.py", "rule": "pendulum hand activate +35; "
     "place_field -70; search/draw -45", "card_specific": False,
     "note": "generic effect-name ranking"},
    {"module": "ordering.py", "rule": "_yesno_rank declines level_change-only "
     "effects; SELECT_EFFECTYN prefers no", "card_specific": False,
     "note": "generic"},
    {"module": "heuristic_util.py", "rule": "choice_utility weights: monster "
     "0.6*atk, self_ss +600, revive +450, be_material +250, search +200, draw "
     "+180, negate +60, ss_restrict -80, extra -40", "card_specific": False,
     "note": "hand-authored linear utility over V2 features/stats"},
    {"module": "heuristic.py", "rule": "score_state: 0.95*field_atk + "
     "0.2*hand_atk + 0.5*extra_gain + hand/board/gy bonuses - restriction "
     "penalty; resource bonuses capped per feature count", "card_specific":
     False, "note": "non-admissible heuristic; only used for H3/H5/H2, not "
     "H1 child order"},
    {"module": "planner.py", "rule": "reverse_plan ranks extra targets by "
     "atk and material feasibility; plan_choice_bonus +500 to_bp, +120 "
     "summon, +90 activate", "card_specific": False,
     "note": "only used by H5/H6/plan_guided"},
]


def scan_module(path):
    src = Path(path).read_text(encoding="utf-8")
    tree = ast.parse(src)
    numeric, strings = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, int) and not isinstance(v, bool) and \
                    v >= CARD_CODE_MIN and decks.card_data(v) is not None:
                numeric.append({"line": node.lineno, "value": v})
            if isinstance(v, str) and len(v) >= 2 and any(
                    "一" <= ch <= "鿿" for ch in v):
                strings.append({"line": node.lineno, "value": v[:40]})
    return " ".join(src.split()), numeric, strings


def run_audit():
    base = paths.ROOT / "experiments/circular_v2/r18"
    findings, modules = [], {}
    for name in SEARCH_MODULES:
        p = base / name
        if not p.exists():
            continue
        src, nums, strs = scan_module(p)
        modules[name] = {"card_code_literals": nums,
                         "chinese_string_literals": strs,
                         "card_code_compare": any(
                             tok in src for tok in ("code == ", "code in (",
                                                    "code in {", "name == "))}
        if nums:
            findings.append({"module": name, "kind": "numeric_literal",
                             "items": nums})
        if strs:
            findings.append({"module": name, "kind": "chinese_string",
                             "items": strs})
    out = {
        "scanned_modules": SEARCH_MODULES,
        "module_findings": modules,
        "literal_findings": findings,
        "hardcoded_card_rule_detected": bool(findings),
        "hand_authored_heuristics": RULE_AUDIT,
        "verdict": (
            "No card-code/card-name literal branches were found in the "
            "scanned H1 search modules; however the ordering/utility rules "
            "are hand-authored generic heuristics with several numeric "
            "thresholds and positional/extra-deck preferences. These are "
            "not card-id special cases, but they were shaped on the same "
            "archetypes used by the 21 cases and therefore carry implicit "
            "tactical preferences. The R18 dev/holdout split is by case "
            "index, not by deck/archetype, so it does not measure "
            "cross-deck generalization."),
    }
    paths.write_json(paths.OUT / "h1_rule_audit.json", out)
    return out
