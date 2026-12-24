"""Local duel state container for R23 simulation."""
from . import identity as ID


class State:
    def __init__(self):
        self.hand = []
        self.mzone = []
        self.emz = []
        self.szone = []
        self.fzone = []
        self.pzone = []
        self.grave = []
        self.removed = []
        self.deck = {}
        self.extra = {}
        self.opp = {"mzone": [], "szone": [], "grave": [], "removed": [],
                    "hand": [], "deck": {}}
        self.normal_used = 0
        self.extra_normal = 0
        self.hopt = set()
        self.locks = []
        self.lp = 8000
        self.turn = 1
        self.phase = "main1"
        self.drawn = 0
        self.flags = {}
        self.pending = []
        self.events = []
        self.next_uid = 1

    def clone(self):
        s = State.__new__(State)
        for k in ("hand", "mzone", "emz", "szone", "fzone", "pzone",
                  "grave", "removed"):
            setattr(s, k, [dict(x) for x in getattr(self, k)])
        s.deck = dict(self.deck)
        s.extra = dict(self.extra)
        s.opp = {k: ([dict(x) for x in v] if isinstance(v, list) else dict(v))
                 for k, v in self.opp.items()}
        for k in ("normal_used", "extra_normal", "lp", "turn", "phase",
                  "drawn", "next_uid"):
            setattr(s, k, getattr(self, k))
        s.hopt = set(self.hopt)
        s.locks = [dict(x) for x in self.locks]
        s.flags = {k: (list(v) if isinstance(v, list) else v)
                   for k, v in self.flags.items()}
        s.pending = [dict(x) for x in self.pending]
        s.events = []
        return s

    def new_inst(self, cid, ident=None, token=False, prov="initial",
                 faceup=True):
        ident = ident or ID.identity(cid)
        inst = {"uid": self.next_uid, "cid": int(cid), "ident": ident,
                "token": bool(token), "prov": prov, "faceup": bool(faceup),
                "set_turn": None, "ready_same_turn": False,
                "enter_turn": self.turn, "origin_extra": False}
        self.next_uid += 1
        return inst

    def add_cid(self, cid, count=1):
        self.deck[int(cid)] = self.deck.get(int(cid), 0) + int(count)

    def add_extra(self, cid, count=1):
        self.extra[int(cid)] = self.extra.get(int(cid), 0) + int(count)
