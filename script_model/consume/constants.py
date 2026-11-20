"""只读同包 constant.lua 的 V2 常量赋值，不执行库初始化或回读 Lua。"""
from .operations import binary
from .values import PendingValue, Site


def load_constants(script):
    values = {}
    site = Site(script.get("source", {}).get("path", ""), None)

    def evaluate(x):
        tag = x["node"]
        if tag == "Lit":
            return x["value"]
        if tag in ("Name", "ConstRef"):
            return values.get(x.get("id", x.get("name")))
        if tag == "Paren":
            return evaluate(x["expr"])
        if tag == "BinOp":
            return binary(x["op"], evaluate(x["lhs"]), evaluate(x["rhs"]), x, site)
        return PendingValue(x, site, "constant_unresolved")

    for s in (script.get("top_body") or {}).get("body", []):
        if s["node"] != "Assign":
            continue
        for t, v in zip(s["targets"], s["values"]):
            if t["node"] == "Name":
                got = evaluate(v)
                if type(got) in (int, float, str, bool):
                    values[t["id"]] = got
    return values
