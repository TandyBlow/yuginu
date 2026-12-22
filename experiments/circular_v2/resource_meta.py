"""Card metadata and location helpers from cards.cdb and snapshots."""
import sqlite3

from .card_data import FILLERS

TYPE_LINK = 0x4000000
TYPE_XYZ = 0x800000
REASON_COST = 0x80
REASON_EFFECT = 0x40
REASON_MATERIAL = 0x8
REASON_RELEASE = 0x2
REASON_DRAW = 0x2000000
REASON_XYZ = 0x200000
REASON_LINK = 0x10000000
REASON_SYNCHRO = 0x80000
REASON_DESTROY = 0x1

ZONE_LOC = {"hand": 2, "mzone": 4, "szone": 8, "grave": 16, "removed": 32, "extra": 64}
ZONE_ORDER = ("hand", "mzone", "szone", "grave", "removed", "extra")


class CardMeta:
    def __init__(self, cdb_path):
        self.db = sqlite3.connect(f"file:{cdb_path}?mode=ro", uri=True)
        self.cache = {}

    def get(self, code):
        if code not in self.cache:
            row = self.db.execute(
                "select type,level,race,attribute,atk,def,setcode from datas where id=?",
                (code,)).fetchone()
            if row is None:
                self.cache[code] = {"type": 0, "level": 0, "race": 0, "attribute": 0,
                                    "atk": 0, "def": 0, "setcode": 0}
            else:
                typ, level, race, attr, atk, df, setcode = row
                self.cache[code] = {"type": typ, "level": level & 255, "race": race,
                                    "attribute": attr, "atk": atk, "def": df,
                                    "setcode": setcode,
                                    "link_marker": df if typ & TYPE_LINK else 0}
        return self.cache[code]

    def close(self):
        self.db.close()


def card_locations(snap):
    loc = {}
    for p in (0, 1):
        for name in ZONE_ORDER:
            for c in snap["zones"][str(p)][name]:
                loc[c["fid"]] = {"zone": name, "loc": ZONE_LOC[name], "player": p,
                                 "seq": c["sequence"], "code": c["code"],
                                 "disabled": c["disabled"], "overlay_of": None}
                if name == "mzone":
                    for o in c["overlays"]:
                        loc[o["fid"]] = {"zone": "overlay", "loc": 128, "player": p,
                                         "seq": c["sequence"], "code": o["code"],
                                         "disabled": False, "overlay_of": c["fid"],
                                         "overlay_index": o["index"]}
        for c in snap["deck_order"][p]:
            loc[c["fid"]] = {"zone": "deck", "loc": 1, "player": p,
                             "seq": c["sequence"], "code": c["code"],
                             "disabled": False, "overlay_of": None}
    return loc


def nonfiller_positions(snap, self_player=0):
    """Stable per-code zone multiset; engine field ids change on zone moves."""
    out = {}
    z = snap["zones"][str(self_player)]
    for name in ZONE_ORDER:
        for c in z[name]:
            if c["code"] not in FILLERS:
                out.setdefault(c["code"], []).append(name)
        if name == "mzone":
            for c in z[name]:
                for o in c["overlays"]:
                    if o["code"] not in FILLERS:
                        out.setdefault(o["code"], []).append("overlay")
    for c in snap["deck_order"][self_player]:
        if c["code"] not in FILLERS:
            out.setdefault(c["code"], []).append("deck")
    return {code: tuple(sorted(zones)) for code, zones in out.items()}


