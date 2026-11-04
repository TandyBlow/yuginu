"""V2 步骤生成；保持分支、goto、局部作用域和 Lua 多值上下文。"""
from .emitexpr import EmitError, expr, exprs


def block(value):
    return "\n".join(step(s) for s in value.get("body", []))


def step(s):
    tag = s["node"]
    if tag in ("LocalAssign", "Assign"):
        head = "local " if tag == "LocalAssign" else ""
        values = "=" + exprs(s["values"]) if s.get("values") else ""
        return head + exprs(s["targets"]) + values
    if tag == "CallStep":
        return expr(s["expr"])
    if tag == "ReturnStep":
        # A return may be followed by unreachable indexed steps; do keeps Lua grammar valid.
        return "do return " + exprs(s.get("values") or []) + " end"
    if tag == "BreakStep":
        return "do break end"
    if tag == "LabelStep":
        return "::" + s["label"] + "::"
    if tag == "GotoStep":
        return "goto " + s["label"]
    if tag == "DoStep":
        return "do\n" + block(s["body"]) + "\nend"
    if tag == "IfStep":
        parts = []
        for i, b in enumerate(s["branches"]):
            parts.append(("if " if i == 0 else "elseif ") + expr(b["cond"]) + " then\n" + block(b["body"]))
        if s.get("orelse"):
            parts.append("else\n" + block(s["orelse"]))
        return "\n".join(parts) + "\nend"
    if tag == "ForNumStep":
        bounds = expr(s["start"]) + "," + expr(s["stop"])
        if s.get("step"):
            bounds += "," + expr(s["step"])
        return f"for {s['var']}={bounds} do\n{block(s['body'])}\nend"
    if tag == "ForInStep":
        return "for " + ",".join(s["targets"]) + " in " + exprs(s["iter_exprs"]) + " do\n" + block(s["body"]) + "\nend"
    if tag == "WhileStep":
        return "while " + expr(s["cond"]) + " do\n" + block(s["body"]) + "\nend"
    if tag == "RepeatStep":
        return "repeat\n" + block(s["body"]) + "\nuntil " + expr(s["cond"])
    if tag == "LocalFuncDef":
        return "local function " + s["name"] + expr(s["func"])[len("function"):]
    raise EmitError(f"unsupported step: {tag}")


def script(d):
    # Named declarations are indexed separately in V2; source spans place them among top steps.
    items = [(s.get("span"), step(s)) for s in (d.get("top_body") or {}).get("body", [])]
    for key, fn in d.get("functions", {}).items():
        params = list(fn.get("params") or [])
        if fn.get("varargs"):
            params.append("...")
        body = f"function {key}({','.join(params)})\n{block(fn['body'])}\nend"
        items.append((fn.get("span"), body))
    if any(line is None for line, _ in items):
        raise EmitError("native compilation requires source spans for top declarations")
    return ("-- generated exclusively from V2 functions/top_body\n" +
            "\n".join(body for _, body in sorted(items, key=lambda pair: pair[0])) + "\n").encode("utf-8")
