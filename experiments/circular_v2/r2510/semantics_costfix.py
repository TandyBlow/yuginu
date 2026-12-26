"""Hand-zone cost completion for parsed card semantics."""
import re
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C


@lru_cache(maxsize=256)
def _archetype_setcodes(name):
    """Resolve a quoted series name to setcodes via matching card names."""
    sets = None
    for cid in C.all_ids():
        nm = C.meta(cid).get("name") or ""
        if name in nm:
            sc = set(C.setcodes(cid))
            sets = sc if sets is None else (sets & sc)
            if not sets:
                break
    return sorted(sets or ())


def _fix_costs(a, cid):
    """Complete hand-zone costs the V2 extractor left with empty zones."""
    txt = a.get("text") or ""
    m = re.search(r"从手卡让(\d+)张(?:其他)?的?[「『]([^」』]+)[」』]卡回到卡组",
                  txt)
    if not m:
        return
    sets = _archetype_setcodes(m.group(2))
    out = []
    for c in a.get("costs") or ():
        c = dict(c)
        if c.get("kind") == "return_to_deck" and not c.get("zones"):
            c["zones"] = ["HAND"]
            c["count"] = max(int(c.get("count") or 1), int(m.group(1)))
            if sets:
                flt = dict(c.get("filter") or {})
                flt["setcards"] = sorted(set(flt.get("setcards") or []) |
                                         set(sets))
                c["filter"] = flt
        out.append(c)
    a["costs"] = out
