"""Instrument the mapper per candidate family, preserving its binding-time semantics."""
from . import walk
from .capabilities import METHOD_FAMILIES
from .map import (_explicit_nondeck, _has_const, _literal_nonpositive,
                  _prov_key, _provenance, _walk_calls)
from .summon import complete_arity_violation


def mapper_outcomes(script):
    """(transient AST identity, family, outcome); identity never enters artifacts."""
    outcomes, interned = [], {}

    def prov(value, bindings):
        result = _provenance(value, bindings)
        if isinstance(result, dict):
            result = interned.setdefault(_prov_key(result), result)
        return result

    for fname, definition in (script.get("functions") or {}).items():
        def on_expr(expr, span, bindings):
            calls = []
            _walk_calls(expr, calls, span)
            for method, node, position in calls:
                for family in METHOD_FAMILIES.get(method, ()):
                    outcome = "mapped"
                    args = node.get("args") or []
                    if family == "SEARCH":
                        arg = (args or [{}])[0]
                        value = bindings.get(arg.get("id")) \
                            if arg.get("node") == "Name" else None
                        if isinstance(value, dict) and value is not walk.UNKNOWN \
                                and not _has_const(value, "LOCATION_DECK") \
                                and _explicit_nondeck(value):
                            outcome = "rule_excluded"
                    elif family in ("DRAW", "LP_DAMAGE") and _literal_nonpositive(args):
                        outcome = "rule_excluded"
                    elif family == "SPECIAL_SUMMON_COMPLETE" \
                            and complete_arity_violation(args):
                        outcome = "unsupported"  # 契约 arity=0：镜像 mapper 判据
                    outcomes.append((id(node), family, outcome))
        walk.visit(definition.get("body"), {}, on_expr, prov)
    return outcomes
