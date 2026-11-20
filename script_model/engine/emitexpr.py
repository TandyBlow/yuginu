"""从 V2 表达式生成 Lua；未支持节点拒绝，不读取原 Lua 补表达式。"""
import math


class EmitError(ValueError):
    pass


def literal(v):
    if v is None:
        return "nil"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, str):
        chars = []
        for ch in v:
            n = ord(ch)
            chars.append("\\" + ch if ch in ('"', "\\") else
                         f"\\{n:03d}" if n < 32 or n == 127 else ch)
        return '"' + "".join(chars) + '"'
    if type(v) in (int, float) and math.isfinite(v):
        return repr(v)
    raise EmitError(f"unsupported literal {v!r}")


def expr(x):
    from .emitsteps import block
    tag = x["node"]
    if tag == "Lit":
        return literal(x["value"])
    if tag in ("Name", "ConstRef"):
        return x.get("id", x.get("name"))
    if tag == "Field":
        return f"{prefix(x['obj'])}.{x['name']}"
    if tag == "DynIndex":
        return f"{prefix(x['obj'])}[{expr(x['key'])}]"
    if tag == "Paren":
        return f"({expr(x['expr'])})"
    if tag == "BinOp":
        return f"({expr(x['lhs'])} {x['op']} {expr(x['rhs'])})"
    if tag == "UnOp":
        return f"({x['op']} {expr(x['operand'])})"
    if tag == "Call":
        return f"{prefix(x['callee'])}({exprs(x.get('args') or [])})"
    if tag == "Invoke":
        return f"{prefix(x['obj'])}:{x['method']}({exprs(x.get('args') or [])})"
    if tag == "Vararg":
        return "..."
    if tag == "FuncLit":
        params = list(x["params"])
        if x.get("varargs"):
            params.append("...")
        return f"function({','.join(params)})\n{block(x['body'])}\nend"
    if tag == "TableLit":
        entries = []
        for e in x["entries"]:
            key = f"[{expr(e['key'])}]=" if e.get("key") is not None else ""
            entries.append(key + expr(e["value"]))
        return "{" + ",".join(entries) + "}"
    raise EmitError(f"unsupported expression: {tag}")


def exprs(values):
    return ",".join(expr(v) for v in values)


def prefix(x):
    # Lua prefixexp permits names, calls and parenthesized expressions.
    text = expr(x)
    return text if x["node"] in ("Name", "Field", "DynIndex", "Call", "Invoke", "Paren") else f"({text})"
