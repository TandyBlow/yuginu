"""Label parsing helpers for plan-guided action matching."""


def _parse_label(label):
    parts = label.split(":")
    pref = parts[0]
    out = {"prefix": pref, "code": None, "desc_idx": None,
           "place": None}
    if pref in ("activate", "spsummon", "summon", "chain", "attack", "select"):
        for p in parts[1:]:
            if p.startswith("c") and p[1:].isdigit():
                out["code"] = int(p[1:])
                break
    if pref in ("activate", "chain") and out["code"]:
        for p in parts[1:]:
            if p.startswith("d") and p[1:].isdigit():
                out["desc_idx"] = int(p[1:]) - out["code"] * 16
                break
    if pref == "yes" and len(parts) > 1 and parts[1].startswith("c"):
        out["code"] = int(parts[1][1:])
    if pref == "place" and len(parts) > 1:
        vals = parts[1].split(",")[0].split("/")
        if len(vals) == 3:
            out["place"] = tuple(int(x) for x in vals)
    return out


def _choice_codes(choice):
    return [r["code"] for r in choice.get("cards", ())]
