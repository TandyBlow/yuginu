"""Generic activation preconditions inferred from card text."""
import re

from . import card_meta as CM
from . import resources as RS


def _req(patterns, count=1, text=""):
    return {
        "kind": "generic_card", "zone": "mzone",
        "patterns": list(patterns), "count": int(count),
        "consume": False,
        "evidence": {"source": "card_text_condition", "text": text},
    }


def conditions_for_op(op):
    if op.get("type") not in ("activate", "chain"):
        return []
    code = op.get("code")
    if not code:
        return []
    desc = CM.meta(code).get("desc") or ""
    out = []
    m = re.search(
        r"从额外卡组特殊召唤的([^，。；\n]{0,12}?)怪兽在自己场上存在",
        desc)
    if m:
        pats = ["monster", "extra_deck_monster"]
        phrase = m.group(1) or ""
        for cn, en in RS.CN_RACE.items():
            if cn in phrase:
                pats.append("race:" + en)
                break
        out.append(_req(pats, 1, m.group(0)))
    m = re.search(r"自己场上(?:有|存在)(\d+)只以上的?怪兽",
                  desc.split("②")[0])
    if m:
        out.append(_req(["monster"], int(m.group(1)), m.group(0)))
    m = re.search(r"自己场上(?:有|存在)[^，。；\n]{0,8}?怪兽",
                  desc.split("②")[0])
    if m and not any(r["count"] > 1 for r in out):
        out.append(_req(["monster"], 1, m.group(0)))
    if re.search(r"额外怪兽区域没有(?:自己)?怪兽存在", desc):
        r = _req(["monster", "extra_deck_monster"], 1,
                 "额外怪兽区域没有怪兽存在")
        r["absent"] = True
        out.append(r)
    m = re.search(r"自己场上没有怪兽存在", desc)
    if m:
        r = _req(["monster"], 1, m.group(0))
        r["absent"] = True
        out.append(r)
    return out
