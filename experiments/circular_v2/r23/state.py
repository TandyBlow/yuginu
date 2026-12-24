"""Local game state for bounded resource-reachability exploration."""
import re

from . import identity as ID
from . import materials as MAT

FILLER_CID = -1


def _token_ident(desc, name, race_zh, attr_zh, level, atk, defn):
    race_key = MAT._RACE_WORDS.get(race_zh.rstrip("族"), "")
    attr_key = MAT._ATTR_WORDS.get(attr_zh, "")
    race = race_key or race_zh
    attr = attr_key or attr_zh
    rmap = {v: k for k, v in ID.RACES.items()}
    amap = {v: k for k, v in ID.ATTRS.items()}
    arch = []
    for a in MAT._arch_maps()["sc_to_name"].values():
        if a and a in name:
            arch.append(a)
    return {
        "code": 0, "name": name, "desc": "", "name_key": "tok:" + name,
        "flags": {"monster": True, "spell": False, "trap": False,
                  "normal": True, "effect": False, "fusion": False,
                  "synchro": False, "tuner": False, "xyz": False,
                  "link": False, "pendulum": False, "extra_deck": False,
                  "vanilla": True},
        "race": race, "attr": attr, "level": level, "rank": 0, "link": 0,
        "type": ID.TYPE_MONSTER | ID.TYPE_NORMAL,
        "race_id": rmap.get(race, 0), "attr_id": amap.get(attr, 0),
        "atk": atk, "def": defn, "atk_raw": atk, "def_raw": defn,
        "is_token": True, "archetypes": arch,
        "archetype_ids": [MAT._arch_to_sc(a) for a in arch
                          if MAT._arch_to_sc(a) is not None],
        "setcode": 0, "scales": (0, 0), "arrows": [],
    }


def parse_tokens(desc):
    out = []
    for m in re.finditer(r"「([^」]+)」（([^·]+)·([^·]+)·(\d+)星·攻/守"
                         r"(\d+)）", desc or ""):
        name, race, attr, lv, ad = m.groups()
        out.append(_token_ident(desc, name, race, attr, int(lv), int(ad),
                                int(ad)))
    return out



from .state_class import State


def find_inst(state, uid):
    for z in ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed"):
        for x in getattr(state, z):
            if x["uid"] == uid:
                return z, x
    for z in ("mzone", "szone", "grave", "removed", "hand"):
        for x in state.opp.get(z, ()):
            if x["uid"] == uid:
                return "opp_" + z, x
    return None, None


def remove_inst(state, uid):
    z, x = find_inst(state, uid)
    if x is None:
        return None, None
    if z.startswith("opp_"):
        state.opp[z[4:]] = [i for i in state.opp[z[4:]]
                            if i["uid"] != uid]
    else:
        setattr(state, z, [i for i in getattr(state, z)
                           if i["uid"] != uid])
    return z, x


def put_in_zone(state, inst, zone, owner="self"):
    if owner == "opp":
        state.opp.setdefault(zone, []).append(inst)
    elif zone in ("deck", "extra"):
        getattr(state, zone)[int(inst["cid"])] = \
            getattr(state, zone).get(int(inst["cid"]), 0) + 1
    else:
        getattr(state, zone).append(inst)


def free_mzone(state, include_emz=False):
    n = 5 - len(state.mzone)
    if include_emz:
        n += 1 - len(state.emz)
    return max(0, n)


def normal_slots(state):
    return max(0, 1 - state.normal_used) + state.extra_normal


def make_initial(main_cids, hand_cids, extra_cids=None, opp=None):
    s = State()
    hand_counts = {}
    for c in hand_cids:
        hand_counts[int(c)] = hand_counts.get(int(c), 0) + 1
    deck_counts = {}
    for c in main_cids:
        deck_counts[int(c)] = deck_counts.get(int(c), 0) + 1
    for c, n in hand_counts.items():
        deck_counts[c] = max(0, deck_counts.get(c, 0) - n)
    s.deck = {c: n for c, n in deck_counts.items() if n > 0}
    for c in extra_cids or []:
        s.extra[int(c)] = s.extra.get(int(c), 0) + 1
    for c in hand_cids:
        s.hand.append(s.new_inst(c, prov="initial"))
    if opp:
        for z in ("mzone", "szone", "grave", "removed", "hand"):
            for c in opp.get(z, ()):
                if c == "token":
                    continue
                s.opp[z].append(s.new_inst(c, prov="opp_initial"))
    return s


def state_sig(s):
    def zsig(zone):
        return tuple(sorted((x["cid"], x["ident"].get("level") or 0,
                             x.get("token", False),
                             x.get("ready_same_turn", False))
                            for x in zone))
    deck = tuple(sorted((c, n) for c, n in s.deck.items() if n > 0))
    extra = tuple(sorted((c, n) for c, n in s.extra.items() if n > 0))
    opp = tuple(tuple(sorted(x["cid"] for x in s.opp.get(z, ())))
                for z in ("mzone", "szone", "grave", "removed", "hand"))
    locks = tuple(sorted((lk.get("kind"), lk.get("fn_name") or "",
                          lk.get("card")) for lk in s.locks))
    flags = (len(s.flags.get("extra_summoned", ())),
             len(s.flags.get("fetched", ())),
             len(s.flags.get("deck_sent", ())),
             s.flags.get("extra_normal_effects", 0),
             s.flags.get("trap_same_turn_effects", 0))
    pending = tuple(sorted((p.get("cid"), p.get("eid"),
                            p.get("event_type"))
                           for p in s.pending or ()))
    return (zsig(s.hand), zsig(s.mzone), zsig(s.emz), zsig(s.szone),
            zsig(s.fzone), zsig(s.pzone), zsig(s.grave),
            tuple(sorted(x["cid"] for x in s.removed)), deck, extra,
            s.normal_used, s.extra_normal, tuple(sorted(s.hopt)), locks,
            s.drawn, s.lp, opp, flags, pending)
