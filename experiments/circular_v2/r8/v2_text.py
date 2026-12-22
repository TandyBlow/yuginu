"""Serialize V2 function AST nodes to Lua-like text (generic, no raw Lua)."""
import json

INDENT = "  "


def _lit(v):
    if v is None:
        return "nil"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def expr(node, ind=0):
    if node is None:
        return "nil"
    if isinstance(node, str):
        return node
    if isinstance(node, (int, float, bool)):
        return _lit(node)
    if isinstance(node, list):
        return ",".join(expr(x, ind) for x in node)
    kind = node.get("node")
    if kind == "Name":
        return str(node.get("id"))
    if kind == "ConstRef":
        return str(node.get("name"))
    if kind == "Lit":
        return _lit(node.get("value"))
    if kind == "Field":
        return f"{expr(node.get('obj'), ind)}.{node.get('name')}"
    if kind == "DynIndex":
        return f"{expr(node.get('obj'), ind)}[{expr(node.get('key'), ind)}]"
    if kind == "BinOp":
        return (f"({expr(node.get('lhs'), ind)} {node.get('op')} "
                f"{expr(node.get('rhs'), ind)})")
    if kind == "UnOp":
        op = str(node.get("op"))
        sp = " " if op == "not" else ""
        return f"({op}{sp}{expr(node.get('operand'), ind)})"
    if kind == "Paren":
        return f"({expr(node.get('expr'), ind)})"
    if kind == "Call":
        args = ",".join(expr(a, ind) for a in node.get("args", ()))
        return f"{expr(node.get('callee'), ind)}({args})"
    if kind == "Invoke":
        args = ",".join(expr(a, ind) for a in node.get("args", ()))
        return (f"{expr(node.get('obj'), ind)}:{node.get('method')}"
                f"({args})")
    if kind == "TableLit":
        parts = []
        for ent in node.get("entries", ()):
            if ent.get("key") is not None:
                parts.append(f"[{expr(ent.get('key'), ind)}]="
                             f"{expr(ent.get('value'), ind)}")
            else:
                parts.append(expr(ent.get("value"), ind))
        return "{" + ",".join(parts) + "}"
    return f"--[[unknown_node:{kind}]]"


def _statements(node, ind):
    pad = INDENT * ind
    out = []
    for st in (node or {}).get("body", ()):
        out.extend(stmt(st, ind))
    return out


def stmt(node, ind=0):
    pad = INDENT * ind
    kind = node.get("node")
    if kind == "CallStep":
        return [pad + expr(node.get("expr"), ind)]
    if kind == "LocalAssign":
        tg = ",".join(expr(t, ind) for t in node.get("targets", ()))
        vs = ",".join(expr(v, ind) for v in node.get("values", ()))
        return [f"{pad}local {tg}={vs}"]
    if kind == "Assign":
        tg = ",".join(expr(t, ind) for t in node.get("targets", ()))
        vs = ",".join(expr(v, ind) for v in node.get("values", ()))
        return [f"{pad}{tg}={vs}"]
    if kind == "ReturnStep":
        return [pad + "return " + ",".join(
            expr(v, ind) for v in node.get("values", ()))]
    if kind == "IfStep":
        out = []
        branches = list(node.get("branches", ()))
        for i, br in enumerate(branches):
            kw = "if" if i == 0 else "elseif"
            out.append(f"{pad}{kw} {expr(br.get('cond'), ind)} then")
            out.extend(_statements(br.get("body"), ind + 1))
        orelse = node.get("orelse")
        if orelse is not None:
            out.append(f"{pad}else")
            if orelse.get("node") == "Block":
                out.extend(_statements(orelse, ind + 1))
            else:
                out.extend(stmt(orelse, ind + 1))
        out.append(pad + "end")
        return out
    if kind == "ForInStep":
        tg = ",".join(expr(t, ind) for t in node.get("targets", ()))
        it = ",".join(expr(x, ind) for x in node.get("iter_exprs", ()))
        out = [f"{pad}for {tg} in {it} do"]
        out.extend(_statements(node.get("body"), ind + 1))
        out.append(pad + "end")
        return out
    if kind == "ForNumStep":
        out = [f"{pad}for {node.get('var')}={expr(node.get('start'), ind)},"
               f"{expr(node.get('stop'), ind)} do"]
        out.extend(_statements(node.get("body"), ind + 1))
        out.append(pad + "end")
        return out
    if kind == "WhileStep":
        out = [f"{pad}while {expr(node.get('cond'), ind)} do"]
        out.extend(_statements(node.get("body"), ind + 1))
        out.append(pad + "end")
        return out
    if kind == "RepeatStep":
        out = [pad + "repeat"]
        out.extend(_statements(node.get("body"), ind + 1))
        out.append(f"{pad}until {expr(node.get('cond'), ind)}")
        return out
    if kind == "FunctionDef":
        return stmt_fn(node, ind, name=None)
    return [pad + expr(node, ind)]


def stmt_fn(fn, ind=0, name=None):
    pad = INDENT * ind
    params = ",".join(fn.get("params", ()))
    head = f"{pad}function {name or ''}({params})"
    out = [head]
    out.extend(_statements(fn.get("body"), ind + 1))
    out.append(pad + "end")
    return out


def functions_text(doc):
    """Return {name: text} for every V2 FunctionDef plus initial_effect body."""
    funcs = {}
    for name, fn in (doc.get("functions") or {}).items():
        if isinstance(fn, dict) and fn.get("node") == "FunctionDef":
            funcs[name] = "\n".join(stmt_fn(fn, 0, name=name))
    return funcs
