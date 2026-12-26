"""Shared formatting helpers for R25.10 Markdown reports."""
import json

from experiments.circular_v2.r251 import cards as C

from . import paths as P


def load(name, default=None):
    p = P.OUT / name
    if not p.exists():
        return default if default is not None else {}
    return json.load(open(p, encoding="utf-8"))


def nm(cid):
    try:
        return C.name(int(cid))
    except Exception:
        return str(cid)


def names(ids):
    return "、".join("%s(%s)" % (nm(c), c) for c in ids)


def counts_text(counts):
    return "、".join("%s×%s" % (nm(k), v) for k, v in counts.items())


def route_line(r):
    ev = r.get("engine_verify") or {}
    return ("- `%s` | %s | 收益层 %s | core %s | 深度 %s | 引擎 %s" % (
        r.get("route_id"), r.get("route_class"), (r.get("yield") or {}).get("tier"),
        r.get("core_relevance"), r.get("depth"), ev.get("ok")))


def route_steps(r):
    return "\n".join("  %s" % x for x in (r.get("narration") or []))


def route_open(r):
    out = []
    for s in r.get("opening_requirements") or ():
        if s.get("card"):
            out.append("%s(%s)" % (nm(s["card"]), s["card"]))
        elif s.get("filter"):
            out.append("%s[%s]" % (s.get("filter_desc") or "typed", s.get("role")))
        else:
            out.append("任意手卡[%s]" % s.get("role"))
    return " + ".join(out) if out else "无"


def route_end(r):
    fz = r.get("final_zones") or {}
    parts = []
    for z, lab in (("field", "场上"), ("hand", "手卡"), ("grave", "墓地"),
                   ("banished", "除外")):
        if fz.get(z):
            parts.append("%s:%s" % (lab, "、".join(nm(c) for c in fz[z])))
    if r.get("extra_req"):
        parts.append("额外:" + "、".join(nm(c) for c in r["extra_req"]))
    return "；".join(parts) or "无"


def write(name, text):
    P.OUT.mkdir(parents=True, exist_ok=True)
    (P.OUT / name).write_text(text, encoding="utf-8")
    return str(P.OUT / name)
