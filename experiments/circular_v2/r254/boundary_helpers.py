"""Helpers for boundary acceptance evaluation."""
from . import axes as AX, paths as P, profile as PR, relations as REL

FILL = 89631139


def deck(main, extra=()):
    m = list(main) + [FILL] * max(0, 40 - len(main))
    return {"main": m, "extra": list(extra), "side": []}


def axes(file, ydk):
    p = P.OUT / file
    if p.exists():
        return P.read_json(p)
    return AX.discover_axes(P.read_ydk(ydk))


def brief_axes(res, cids=None):
    out = []
    for a in res.get("axes") or ():
        if cids and not set(cids) <= set(a["cards"]):
            continue
        m = a.get("meta") or {}
        out.append({"id": a["id"], "kind": m.get("kind"),
                    "cards": a["cards"], "outputs": a.get("outputs")})
    return out


def run_axes(dk):
    return AX.discover_axes(dk)
