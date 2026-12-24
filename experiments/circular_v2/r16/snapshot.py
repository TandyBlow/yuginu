"""Parse the plain Lua snapshot array into named field state."""

ZONE_ORDER = ("hand", "mzone", "szone", "grave", "removed", "extra")


def _cards(entries, mzone=False):
    out = []
    for e in entries:
        item = {"code": e[0], "sequence": e[1], "position": e[2],
                "disabled": bool(e[3])}
        if mzone:
            item["overlays"] = list(e[4])
        out.append(item)
    return out


def parse_plain(arr):
    if not isinstance(arr, (list, tuple)) or len(arr) < 22:
        return None
    snap = {
        "turn_player": arr[0], "turn_count": arr[1], "phase": arr[2],
        "lp": [arr[3], arr[4]], "deck_counts": [arr[5], arr[6]],
        "zones": {"0": {}, "1": {}},
    }
    for p in (0, 1):
        for zi, name in enumerate(ZONE_ORDER):
            snap["zones"][str(p)][name] = _cards(
                arr[7 + 6 * p + zi], mzone=(name == "mzone"))
    snap["normal_summon_activity"] = list(arr[19])
    snap["deck_order"] = [
        [{"code": c, "sequence": s} for c, s in arr[20][p]] for p in (0, 1)
    ]
    snap["activity"] = [list(x) for x in arr[21]]
    return snap


def summary(snap):
    if snap is None:
        return None
    def codes(p, z):
        return [c["code"] for c in snap["zones"][str(p)][z]]
    return {
        "turn": snap["turn_count"], "turn_player": snap["turn_player"],
        "phase": snap["phase"], "lp": list(snap["lp"]),
        "deck_counts": list(snap["deck_counts"]),
        "hand": [len(codes(0, "hand")), len(codes(1, "hand"))],
        "mzone": [codes(0, "mzone"), codes(1, "mzone")],
        "szone": [codes(0, "szone"), codes(1, "szone")],
        "grave": [codes(0, "grave"), codes(1, "grave")],
        "removed": [codes(0, "removed"), codes(1, "removed")],
        "extra": [codes(0, "extra"), codes(1, "extra")],
    }
