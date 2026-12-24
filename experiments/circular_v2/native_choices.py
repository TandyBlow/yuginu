"""Generate legal response candidates from parsed prompts."""
from itertools import combinations

LOC_MZONE, LOC_SZONE = 4, 8


class UnsupportedPrompt(ValueError):
    def __init__(self, prompt, reason):
        super().__init__(f"{prompt['name']}: {reason}")
        self.prompt, self.reason = prompt, reason


def _i(v, label, cards=()):
    return {"kind": "i", "value": v, "label": label, "cards": list(cards)}


def _b(v, label, cards=()):
    return {"kind": "b", "value": bytes(v), "label": label, "cards": list(cards)}


def _ref(code, player, location, sequence, position=None):
    r = {"code": code, "player": player, "location": location, "sequence": sequence}
    if position is not None:
        r["position"] = position
    return r


def _from_entry(e):
    return _ref(e["code"], e["player"], e["location"], e["sequence"])


def _from_loc(e):
    i = e["info"]
    return _ref(e["code"], i["player"], i["location"], i["sequence"], i.get("position"))


def _card_label(e):
    i = e["info"]
    return f"c{e['code']}@p{i['player']}:{i['location']}:{i['sequence']}"


def _combo_bytes(sel):
    return bytes([len(sel)] + list(sel))


def choices(p):
    t = p["type"]
    if t == 11:
        out = []
        names = ("summon", "spsummon", "reposition", "mset", "sset")
        for li, entries in enumerate(p["lists"]):
            for i, e in enumerate(entries):
                out.append(_i((i << 16) | li, f"{names[li]}:c{e['code']}:{e['location']}:{e['sequence']}", [_from_entry(e)]))
        for i, e in enumerate(p["activate"]):
            out.append(_i((i << 16) | 5, f"activate:c{e['code']}:{e['location']}:{e['sequence']}:d{e['desc']}", [_from_entry(e)]))
        if p.get("to_bp"):
            out.append(_i(6, "to_bp"))
        if p.get("to_ep"):
            out.append(_i(7, "to_ep"))
        if p.get("can_shuffle"):
            out.append(_i(8, "shuffle_hand"))
        return out
    if t == 10:
        out = []
        for i, e in enumerate(p["activate"]):
            out.append(_i((i << 16) | 0, f"activate:c{e['code']}:{e['location']}:{e['sequence']}", [_from_entry(e)]))
        for i, e in enumerate(p["attack"]):
            c = _i((i << 16) | 1, f"attack:c{e['code']}:{e['sequence']}",
                   [_from_entry(e)])
            c["direct"] = e.get("direct", False)
            c["sequence"] = e["sequence"]
            c["code"] = e["code"]
            out.append(c)
        if p.get("to_m2"):
            out.append(_i(2, "to_m2"))
        if p.get("to_ep"):
            out.append(_i(3, "to_ep"))
        return out
    if t in (12, 13):
        desc = p.get("desc", 0)
        if "card" in p:
            c = p["card"]
            what = f"c{c['code']}"
            cards = [_ref(c["code"], c["info"]["player"], c["info"]["location"], c["info"]["sequence"])]
        else:
            what, cards = f"d{desc}", []
        return [_i(1, f"yes:{what}", cards), _i(0, f"no:{what}", cards)]
    if t == 14:
        return [_i(i, f"option:{opt}") for i, opt in enumerate(p["options"])]
    if t == 15:
        n = len(p["cards"])
        lo, hi = p["min"], min(p["max"], n)
        out = []
        for k in range(lo, hi + 1):
            for idxs in combinations(range(n), k):
                cards = [_from_loc(p["cards"][i]) for i in idxs]
                label = "select:none" if k == 0 else "select:" + ",".join(_card_label(p["cards"][i]) for i in idxs)
                out.append(_b(_combo_bytes(idxs), label, cards))
        if p.get("cancelable"):
            out.append(_i(-1, "cancel"))
        return out
    if t == 20:
        n = len(p["cards"])
        out = []
        for k in range(0, min(p["max"], n) + 1):
            for idxs in combinations(range(n), k):
                weight = sum(p["cards"][i]["release_param"] for i in idxs)
                if weight < p["min"]:
                    continue
                cards = [_from_entry(p["cards"][i]) for i in idxs]
                out.append(_b(_combo_bytes(idxs), "tribute:" + ",".join(f"c{p['cards'][i]['code']}" for i in idxs), cards))
        if p.get("cancelable"):
            out.append(_i(-1, "cancel"))
        return out
    if t == 16:
        out = []
        for i, e in enumerate(p["chains"]):
            loc = e["info"]
            ref = _ref(e["code"], loc["player"], loc["location"], loc["sequence"])
            out.append(_i(i, f"chain:{i}:c{e['code']}:d{e['desc']}:{loc['location']}:{loc['sequence']}", [ref]))
        if not p.get("forced"):
            out.append(_i(-1, "no_chain"))
        return out
    if t in (18, 24):
        cells = _place_cells(p)
        count = p["count"]
        if count == 0:
            if not cells:
                return [_b([0, 0, 0], "place:none")]
            count = 1
        out = []
        for combo in combinations(cells, count):
            flat, ok, selected = [], True, 0
            for pl, loc, seq in combo:
                sel = 1 << (seq + (0 if pl == p["player"] else 16) + (0 if loc == LOC_MZONE else 8))
                if sel & selected:
                    ok = False
                    break
                selected |= sel
                if sel & (1 << 5):
                    selected |= 1 << (16 + 6)
                if sel & (1 << 6):
                    selected |= 1 << (16 + 5)
                flat += [pl, loc, seq]
            if ok:
                out.append(_b(flat, "place:" + ",".join(f"{a}/{b}/{c}" for a, b, c in combo)))
        return out
    if t == 19:
        return [_i(bit, f"position:{bit}") for bit in (1, 2, 4, 8) if p["positions"] & bit]
    if t in (140, 141):
        bits = [1 << i for i in range(32) if p["available"] & (1 << i)]
        k = min(p["count"], len(bits))
        out = []
        for combo in combinations(bits, k):
            mask = 0
            for b in combo:
                mask |= b
            out.append(_i(mask, f"{p['name']}:{mask:#x}"))
        return out
    if t == 143:
        return [_i(i, f"number_option:{i}:{opt}") for i, opt in enumerate(p["options"])]
    if t == 132:
        return [_i(i, f"rps:{i}") for i in (1, 2, 3)]
    if t == 26:
        cards = p["select"] + p["unselect"]
        out = []
        for i, c in enumerate(cards):
            loc = c["info"]
            out.append(_b([1, i], f"unselect_pick:{_card_label(c)}:i{i}", [_from_loc(c)]))
        if p.get("finishable") or p.get("cancelable"):
            out.append(_i(-1, "finish" if p.get("finishable") else "cancel"))
        return out
    if t == 23:
        from .native_choices_extra import select_sum_choices
        return select_sum_choices(p)
    if t in (142, 144):
        from .native_choices_extra import announce_choices
        return announce_choices(p)
    if t == 25:
        raise UnsupportedPrompt(p, "sort card not implemented")
    if t == 22:
        raise UnsupportedPrompt(p, "select counter not implemented")
    raise UnsupportedPrompt(p, f"prompt type {t} unsupported")


def _place_cells(p):
    flag, player = p["flag"], p["player"]
    cells = []
    for pl in (0, 1):
        for loc, size in ((LOC_MZONE, 7), (LOC_SZONE, 8)):
            for seq in range(size):
                sel = 1 << (seq + (0 if pl == player else 16) + (0 if loc == LOC_MZONE else 8))
                if (sel & flag) == 0:
                    cells.append((pl, loc, seq))
    return cells
