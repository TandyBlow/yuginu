"""Structural source helpers, deliberately excluding opaque calls and control transfers."""
from .walk import escape

LOOPS = {"WhileStep", "RepeatStep", "ForNumStep", "ForInStep"}
EXITS = {"ReturnStep", "BreakStep", "GotoStep", "LabelStep"}
ENGINES = {"Duel", "Card", "Group", "Effect", "Debug", "math", "string", "table", "bit", "bit32"}
BUILTINS = {"pairs", "ipairs", "next", "type", "tonumber", "tostring", "select", "unpack"}


def nodes(value, pointer):
    if isinstance(value, dict):
        yield pointer, value
        for key, child in value.items():
            yield from nodes(child, pointer + "/" + escape(key))
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from nodes(child, pointer + "/" + str(i))


def blockers(step, pointer, mapped_or_excluded=()):
    """Conservative barriers; native receiver identity is not inferred for Invoke."""
    reasons = set()
    for site, node in nodes(step, pointer):
        tag = node.get("node")
        if tag in ("FuncLit", "LocalFuncDef"):
            reasons.add("nested_function_scope")
        if tag in EXITS:
            reasons.add("control_transfer")
        if tag == "Invoke":
            reasons.add("opaque_invoke")
        if tag == "Call":
            callee = node.get("callee") or {}
            obj = callee.get("obj") or {}
            if obj.get("id") == "Duel" and callee.get("name") in (
                    "SpecialSummon", "SpecialSummonStep", "SpecialSummonComplete") \
                    and site not in mapped_or_excluded:
                reasons.add("uncovered_protocol_call")
            if not ((callee.get("node") == "Name" and callee.get("id") in BUILTINS)
                    or (callee.get("node") == "Field" and obj.get("node") == "Name"
                        and obj.get("id") in ENGINES)):
                reasons.add("untraced_helper_or_dynamic_call")
            elif obj.get("id") == "Duel" and callee.get("name") in (
                    "BreakEffect", "LoadScript", "SpecialSummonRule"):
                reasons.add("timing_or_unmapped_protocol_boundary")
    return sorted(reasons)


def child_blocks(step, pointer):
    tag = step.get("node")
    if tag == "IfStep":
        for i, branch in enumerate(step.get("branches") or []):
            yield pointer + f"/branches/{i}/body", branch.get("body"), "IfStep"
        if step.get("orelse") is not None:
            yield pointer + "/orelse", step["orelse"], "IfStep"
    elif tag in LOOPS or tag == "DoStep":
        yield pointer + "/body", step.get("body"), tag


def context_flags(step, pointer, inherited):
    kinds = set(inherited)
    kinds.update(n.get("node") for _, n in nodes(step, pointer))
    return {"conditional": "IfStep" in kinds, "looped": bool(kinds & LOOPS)}
