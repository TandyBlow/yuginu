"""Extra-deck material requirement parsing (database + text + V2 hints)."""
import re

from . import identity as ID
from .materials_base import (_ATTR_NAME_TO_ID, _ATTR_WORDS,
                             _RACE_NAME_TO_ID, _RACE_WORDS, _arch_maps,
                             _arch_to_sc, _first_line, _is_card_name)
from .materials_part import _parse_part, describe_materials, part_matches


def parse_materials(code, ident=None):
    ident = ident or ID.identity(code)
    if not ident["flags"].get("extra_deck"):
        return None
    desc = ident.get("desc") or ""
    line = _first_line(desc)
    f = ident["flags"]
    if not line:
        return {"kind": "unknown", "text": "", "status": "unmodeled",
                "parts": [], "source": code}
    if f["link"]:
        kind = "link"
    elif f["xyz"]:
        kind = "xyz"
    elif f["synchro"]:
        kind = "synchro"
    elif f["fusion"]:
        kind = "fusion"
    elif f["ritual"]:
        kind = "ritual"
    else:
        kind = "unknown"
    if kind == "fusion" and ("融合" not in line and "+" not in line and "＋" not in line):
        for ln in desc.splitlines():
            s = ln.strip()
            if not s or s[0] in "①②③④●":
                continue
            if ("融合" in s or "+" in s or "＋" in s or "×" in s) and "怪兽" in s:
                line = s
                break
    text = line
    if "或" in text and "或者" in text:
        return {"kind": kind, "text": text, "status": "unmodeled",
                "parts": [], "source": code,
                "note": "alternative material wording"}
    parts = []
    if kind in ("fusion", "synchro"):
        segs = re.split(r"[＋+]", text)
        if kind == "synchro" and len(segs) == 1:
            m = re.search(r"调整.*?([0-9]+只以上|怪兽[0-9]+只)", text)
            if m:
                segs = ["调整", "调整以外的怪兽1只以上"]
        for s in segs:
            if s.strip():
                parts.append(_parse_part(s, kind))
    elif kind == "xyz":
        parts.append(_parse_part(text, kind))
    elif kind == "link":
        p = _parse_part(text, kind)
        p["link_rating"] = ident["link"] or 0
        if "卡名不同" in text:
            p["distinct_codes"] = True
            p["patterns"].append("distinct_codes")
        if "衍生物以外" in text or "衍生物以外" in text:
            p["exclude_token"] = True
        # link summon needs exactly link rating materials unless text says
        p["count"] = max(p["count"], ident["link"] or p["count"])
        parts.append(p)
    else:
        return {"kind": kind, "text": text, "status": "unmodeled",
                "parts": [], "source": code}
    status = "ok"
    notes = []
    if any("unmodeled" in p["patterns"] for p in parts):
        status = "partial"
    if kind == "fusion" and "融合召唤" in desc and "融合怪兽" in text:
        pass
    if any(tok in text for tok in ("从额外卡组", "接触融合", "灵摆召唤")):
        # Extra-deck contact/pendulum wording needs stricter engine checks.
        if "接触融合" in text:
            status = "partial"
            notes.append("contact fusion not fully modeled")
    return {"kind": kind, "text": text, "status": status, "parts": parts,
            "source": code, "notes": notes, "link_rating": ident.get("link")}


def match_field(field_codes, spec, identities=None, limit=12):
    """Return lists of field indices forming a legal material set."""
    identities = identities or {}
    parts = spec.get("parts") or []
    if not parts:
        return []
    idents = [identities.get(c) or ID.identity(c) for c in field_codes]
    out = []
    used = set()
    chosen = []

    def dfs(pi, consumed):
        if len(out) >= limit:
            return
        if pi == len(parts):
            out.append(tuple(sorted(consumed)))
            return
        part = parts[pi]
        need = part.get("count", 1)
        cand = [i for i, x in enumerate(idents)
                if i not in consumed and part_matches(x, part)]
        if len(cand) < need:
            return
        if part.get("distinct_codes"):
            # choose combos with distinct names
            combos = []
            def pick(start, acc, names):
                if len(acc) == need:
                    combos.append(tuple(acc)); return
                for j in range(start, len(cand)):
                    i = cand[j]
                    nm = idents[i]["name_key"]
                    if nm in names:
                        continue
                    pick(j + 1, acc + [i], names | {nm})
            pick(0, [], set())
        else:
            if need == 1:
                combos = [(i,) for i in cand]
            else:
                from itertools import combinations
                combos = list(combinations(cand, need))
        for comb in combos[:limit]:
            dfs(pi + 1, consumed | set(comb))

    dfs(0, set())
    return out
