"""Entity-aware abstract duel state for R25.2 backward planning."""
from collections import Counter

ZONES = ("DECK", "HAND", "MZONE", "SZONE", "GRAVE", "REMOVED", "EXTRA", "FZONE")
_EV = {"GRAVE": "EVENT_TO_GRAVE", "HAND": "EVENT_TO_HAND",
       "REMOVED": "EVENT_REMOVE", "DECK": "EVENT_TO_DECK"}


class World:
    def __init__(self, deck, hand=(), field=(), grave=(), szone=(),
                 normal_used=False, turn=1, opp_field=()):
        self.next_eid = 0
        self.ents = {}
        self.zones = {z: [] for z in ZONES}
        self.normal_used = bool(normal_used)
        self.turn = int(turn)
        self.used = Counter()
        self.events = []
        self.last_events = []
        self.granted = []
        self.restrictions = []
        self.steps = []
        self.opp_field = list(opp_field)
        self._init_cards(deck, hand, field, grave, szone)

    def _new(self, cid, zone, **kw):
        eid = self.next_eid
        self.next_eid += 1
        self.ents[eid] = {"eid": eid, "cid": int(cid), "zone": zone, **kw}
        self.zones[zone].append(eid)
        return eid

    def _take_existing(self, cid, want_zone, src_zones=("DECK", "EXTRA")):
        cid = int(cid)
        for z in src_zones:
            for eid in list(self.zones[z]):
                if self.ents[eid]["cid"] == cid:
                    self.zones[z].remove(eid)
                    self.ents[eid]["zone"] = want_zone
                    self.zones[want_zone].append(eid)
                    return eid
        return None

    def _init_cards(self, deck, hand, field, grave, szone):
        for cid in deck.get("main") or ():
            self._new(cid, "DECK")
        for cid in deck.get("extra") or ():
            self._new(cid, "EXTRA")
        for cid in hand:
            if self._take_existing(cid, "HAND") is None:
                self._new(cid, "HAND")
        for spec in field:
            if isinstance(spec, dict):
                cid, extra = int(spec["code"]), dict(spec)
            else:
                cid, extra = int(spec), {}
            eid = self._take_existing(cid, "MZONE")
            if eid is None:
                eid = self._new(cid, "MZONE", **extra)
            self.ents[eid].update(extra)
            self.ents[eid]["initial_field"] = True
        for cid in grave:
            if self._take_existing(cid, "GRAVE") is None:
                self._new(cid, "GRAVE")
        for spec in szone:
            cid = int(spec["code"]) if isinstance(spec, dict) else int(spec)
            extra = dict(spec) if isinstance(spec, dict) else {}
            eid = self._take_existing(cid, "SZONE")
            if eid is None:
                eid = self._new(cid, "SZONE", **extra)
            self.ents[eid].update(extra)

    def clone(self):
        w = World.__new__(World)
        w.next_eid = self.next_eid
        w.ents = {k: dict(v) for k, v in self.ents.items()}
        for k, v in self.ents.items():
            if "mats" in v:
                v["mats"] = list(v["mats"])
        w.zones = {z: list(v) for z, v in self.zones.items()}
        w.normal_used = self.normal_used
        w.turn = self.turn
        w.used = self.used.copy()
        w.events = list(self.events)
        w.last_events = list(self.last_events)
        w.granted = [dict(x) for x in self.granted]
        w.restrictions = [dict(x) for x in self.restrictions]
        w.steps = list(self.steps)
        w.opp_field = list(self.opp_field)
        return w

    def zone(self, zone):
        return [self.ents[e] for e in self.zones[zone]]

    def cids(self, zone):
        return [self.ents[e]["cid"] for e in self.zones[zone]]

    def find(self, cid, zone=None):
        cid = int(cid)
        zs = [zone] if zone else ZONES
        for z in zs:
            for eid in self.zones.get(z, ()):
                if self.ents[eid]["cid"] == cid:
                    return self.ents[eid]
        return None

    def move(self, eid, dest, **kw):
        e = self.ents[eid]
        src = e["zone"]
        if eid in self.zones[src]:
            self.zones[src].remove(eid)
        e["zone"] = dest
        e.update(kw)
        self.zones[dest].append(eid)
        if dest in _EV:
            self.last_events.append((_EV[dest], e["cid"], eid))
        return e

    def emit(self, event, cid, eid=None):
        rec = (event, int(cid), eid)
        self.events.append(rec)
        self.last_events.append(rec)

    def clear_window(self):
        self.last_events = []

    def deck_counts(self):
        c = Counter()
        for eid in self.zones["DECK"]:
            c[self.ents[eid]["cid"]] += 1
        return c

    def extra_counts(self):
        c = Counter()
        for eid in self.zones["EXTRA"]:
            c[self.ents[eid]["cid"]] += 1
        return c

    def mzone_cids(self):
        return self.cids("MZONE")

    def emz_count(self):
        return sum(1 for e in self.zone("MZONE") if e.get("emz"))

    def sig(self):
        return (tuple(sorted(self.cids("HAND"))), tuple(sorted(self.cids("DECK"))),
                tuple(sorted(self.cids("EXTRA"))), tuple(sorted(self.cids("GRAVE"))),
                tuple((e["cid"], bool(e.get("emz")), len(e.get("mats") or ()))
                      for e in self.zone("MZONE")),
                tuple(sorted((e["cid"], e.get("set_turn")) for e in self.zone("SZONE"))),
                self.normal_used, self.turn, tuple(sorted(self.used.items())),
                tuple(self.events[-8:]),
                tuple(sorted((g.get("target"), g.get("source"), g.get("cap"))
                             for g in self.granted)))


def from_plan_hand(deck, hand_req, field=(), grave=(), szone=(), normal_used=False):
    """Build a World with the required hand cards taken from the deck."""
    main = Counter(int(x) for x in deck.get("main") or ())
    need = Counter(int(x) for x in hand_req)
    if any(need[c] > main[c] for c in need):
        raise ValueError("inferred hand exceeds deck")
    if field or grave:
        # initial field/grave cards already reduce available deck copies
        for e in list(field) + list(grave):
            cid = int(e["code"]) if isinstance(e, dict) else int(e)
            main[cid] -= 1
    return World({"main": list(main.elements()), "extra": deck.get("extra") or ()},
                 hand=list(need.elements()), field=field, grave=grave,
                 szone=szone, normal_used=normal_used)
