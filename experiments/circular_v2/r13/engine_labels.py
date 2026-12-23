"""Label parsing and engine card helpers for the R13 plan policy."""
from . import common


def codes_in(label):
    out = []
    for tok in str(label).replace(",", ":").replace("@", ":").split(":"):
        if tok.startswith("c") and tok[1:].isdigit():
            out.append(int(tok[1:]))
    return out


def finder(raw, **kw):
    for c in raw:
        lab = str(c.get("label"))
        ok = True
        for k, v in kw.items():
            if k == "exact" and lab != v:
                ok = False
            elif k == "prefix" and not lab.startswith(v):
                ok = False
            elif k == "substr" and v not in lab:
                ok = False
        if ok:
            return c
    return None


def card_type(cid):
    try:
        return (common.card_meta(int(cid)).get("type") or 0)
    except Exception:
        return 0
