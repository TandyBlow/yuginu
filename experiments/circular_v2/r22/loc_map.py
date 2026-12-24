"""Engine location bitmask to resource zone mapping."""
LOC_ZONE = {1: "deck", 2: "hand", 4: "mzone", 8: "szone", 16: "grave",
            32: "removed", 64: "extra", 128: "overlay", 256: "fzone"}


def loc_to_zone(loc):
    try:
        loc = int(loc)
    except Exception:
        return None
    if loc <= 0:
        return None
    if loc & 0x80:
        return "overlay"
    for bit, name in ((0x100, "fzone"), (0x40, "extra"),
                      (0x20, "removed"), (0x10, "grave"), (0x8, "szone"),
                      (0x4, "mzone"), (0x2, "hand"), (0x1, "deck")):
        if loc & bit:
            return name
    return LOC_ZONE.get(loc)
