"""Generic Lua/V2 AST extraction helpers."""
import re

TYPE_BITS = {
    "TYPE_MONSTER": 1, "TYPE_SPELL": 2, "TYPE_TRAP": 4, "TYPE_NORMAL": 16,
    "TYPE_EFFECT": 32, "TYPE_FUSION": 64, "TYPE_RITUAL": 128,
    "TYPE_SYNCHRO": 8192, "TYPE_XYZ": 8388608, "TYPE_LINK": 67108864,
    "TYPE_TUNER": 4096, "TYPE_CONTINUOUS": 131072,
}

LOCATIONS = ("LOCATION_DECK", "LOCATION_HAND", "LOCATION_GRAVE",
             "LOCATION_MZONE", "LOCATION_SZONE", "LOCATION_ONFIELD",
             "LOCATION_EXTRA", "LOCATION_REMOVED")

BLOCK_START = re.compile(r"\b(function|if|for|while)\b")
BLOCK_END = re.compile(r"\bend\b")


def ast_consts(node, out=None):
    if out is None:
        out = []
    if isinstance(node, list):
        for x in node:
            ast_consts(x, out)
    elif isinstance(node, dict):
        kind = node.get("node")
        if kind == "ConstRef":
            out.append(node.get("name"))
        elif kind == "Lit":
            out.append(node.get("value"))
        elif kind == "Name":
            out.append(node.get("id"))
        elif kind == "Field":
            out.append("." + str(node.get("name", "")))
        elif kind == "Call":
            callee = node.get("callee") or {}
            out.append(callee.get("name"))
            ast_consts(node.get("args"), out)
        else:
            for v in node.values():
                if isinstance(v, (dict, list)):
                    ast_consts(v, out)
    return out


def split_top_args(text):
    args, depth, cur = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        args.append("".join(cur).strip())
    return args


def find_calls(text, names):
    out = []
    for name in names:
        for m in re.finditer(re.escape(name) + r"\s*\(", text):
            start = m.end()
            depth, i = 1, start
            while i < len(text) and depth > 0:
                if text[i] == "(":
                    depth += 1
                elif text[i] == ")":
                    depth -= 1
                i += 1
            body = text[start:i - 1]
            out.append((name, split_top_args(body), m.start()))
    out.sort(key=lambda x: x[2])
    return out


def referenced_funcs(args, funcs):
    hit = []
    for a in args:
        for name in re.findall(r"\b([A-Za-z_][\w]*\.[A-Za-z_][\w]*)\b", a):
            if name in funcs:
                hit.append(name)
    return hit
