"""Analyze route traces for card participation, costs, and deck use."""

ACTION_PREFIXES = ("chain", "activate", "summon", "spsummon", "mset", "sset")


def _label_refs(label):
    out = []
    for part in (label or "").replace(":", ",").split(","):
        if part.startswith("c") and "@" in part:
            code = part[1:].split("@", 1)[0]
            if code.isdigit():
                out.append(int(code))
        elif part.startswith("c") and part[1:].isdigit():
            out.append(int(part[1:]))
    return out


def usage_from_trace(trace, fillers=(), self_player=0):
    fillers = set(fillers)
    moves = []
    filler_hits, deck_hits = [], []
    actions, normal_summons = [], []
    filler_label_hits = []
    for s in trace.get("steps", ()):
        label = s.get("label") or ""
        p0 = label.split(":", 1)[0]
        if p0 in ACTION_PREFIXES and s.get("player") == self_player:
            refs = _label_refs(label)
            actions.append({"step": s["step"], "kind": p0, "label": label,
                            "codes": refs})
            if p0 == "summon":
                normal_summons.extend(refs)
            if any(c in fillers for c in refs):
                filler_label_hits.append({"step": s["step"], "label": label})
        elif any(c in fillers for c in _label_refs(label)):
            filler_label_hits.append({"step": s["step"], "label": label})
        for m in s.get("moves", ()):
            rec = {"step": s["step"], "player": m.get("player"),
                   "code": m.get("code"), "name": m.get("name"),
                   "from": m.get("from"), "to": m.get("to")}
            moves.append(rec)
            if m.get("code") in fillers:
                filler_hits.append(rec)
            fr, to = m.get("from") or "", m.get("to") or ""
            if "deck" in fr.split("/") or "deck" in to.split("/"):
                deck_hits.append(rec)
    filler_codes_hit = sorted({r["code"] for r in filler_hits} |
                              {r["code"] for r in moves if r["code"] in fillers})
    return {
        "actions": actions,
        "normal_summons": sorted(set(normal_summons)),
        "filler_moves": filler_hits,
        "filler_label_hits": filler_label_hits[:8],
        "filler_participated": bool(filler_hits or filler_label_hits),
        "filler_codes_hit": filler_codes_hit,
        "filler_from_hand": any("hand" in ((r.get("from") or "").split("/"))
                                for r in filler_hits),
        "deck_moves": deck_hits[:12],
        "uses_deck": bool(deck_hits),
        "moves_count": len(moves),
        "card_codes_moved": sorted({r["code"] for r in moves if r.get("code")}),
    }
