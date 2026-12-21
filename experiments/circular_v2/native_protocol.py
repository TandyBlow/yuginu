"""ocgcore binary message decoder and response buffer helpers."""
import struct

from .native_lengths import UnsupportedMessage, length, u16

MSG = {
    1: "RETRY", 2: "HINT", 5: "WIN", 10: "SELECT_BATTLECMD", 11: "SELECT_IDLECMD",
    12: "SELECT_EFFECTYN", 13: "SELECT_YESNO", 14: "SELECT_OPTION", 15: "SELECT_CARD",
    16: "SELECT_CHAIN", 18: "SELECT_PLACE", 19: "SELECT_POSITION", 20: "SELECT_TRIBUTE",
    22: "SELECT_COUNTER", 23: "SELECT_SUM", 24: "SELECT_DISFIELD", 25: "SORT_CARD",
    26: "SELECT_UNSELECT_CARD", 30: "CONFIRM_DECKTOP", 31: "CONFIRM_CARDS",
    32: "SHUFFLE_DECK", 33: "SHUFFLE_HAND", 35: "SWAP_GRAVE_DECK", 36: "SHUFFLE_SET_CARD",
    37: "REVERSE_DECK", 38: "DECK_TOP", 39: "SHUFFLE_EXTRA", 40: "NEW_TURN", 41: "NEW_PHASE",
    42: "CONFIRM_EXTRATOP", 50: "MOVE", 53: "POS_CHANGE", 54: "SET", 55: "SWAP",
    56: "FIELD_DISABLED", 60: "SUMMONING", 61: "SUMMONED", 62: "SPSUMMONING",
    63: "SPSUMMONED", 64: "FLIPSUMMONING", 65: "FLIPSUMMONED", 70: "CHAINING",
    71: "CHAINED", 72: "CHAIN_SOLVING", 73: "CHAIN_SOLVED", 74: "CHAIN_END",
    75: "CHAIN_NEGATED", 76: "CHAIN_DISABLED", 81: "RANDOM_SELECTED", 83: "BECOME_TARGET",
    90: "DRAW", 91: "DAMAGE", 92: "RECOVER", 93: "EQUIP", 94: "LPUPDATE", 96: "CARD_TARGET",
    97: "CANCEL_TARGET", 100: "PAY_LPCOST", 101: "ADD_COUNTER", 102: "REMOVE_COUNTER",
    110: "ATTACK", 111: "BATTLE", 112: "ATTACK_DISABLED", 113: "DAMAGE_STEP_START",
    114: "DAMAGE_STEP_END", 120: "MISSED_EFFECT", 130: "TOSS_COIN", 131: "TOSS_DICE",
    132: "ROCK_PAPER_SCISSORS", 133: "HAND_RESULT", 140: "ANNOUNCE_RACE",
    141: "ANNOUNCE_ATTRIB", 142: "ANNOUNCE_CARD", 143: "ANNOUNCE_NUMBER",
    144: "ANNOUNCE_CARD_FILTER", 160: "CARD_HINT", 161: "TAG_SWAP", 162: "RELOAD_FIELD",
    163: "AI_NAME", 164: "SHOW_HINT", 165: "PLAYER_HINT", 170: "MATCH_KILL",
    180: "CUSTOM_MSG", 200: "DUEL_WINNER",
}

PROMPT_TYPES = frozenset({10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 22, 23, 24, 25,
                          26, 132, 140, 141, 142, 143, 144})


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def i32(b, o):
    return struct.unpack_from("<i", b, o)[0]


def info(v):
    return {"player": v & 0xFF, "location": (v >> 8) & 0xFF,
            "sequence": (v >> 16) & 0xFF, "position": (v >> 24) & 0xFF}


def decode(buf):
    out = []
    o, n = 0, len(buf)
    while o < n:
        t = buf[o]
        if t in PROMPT_TYPES:
            out.append({"type": t, "name": MSG.get(t, str(t)), "payload": buf[o + 1:],
                        "raw": buf[o:]})
            break
        try:
            ln = length(t, buf, o + 1)
        except (IndexError, UnsupportedMessage):
            raise UnsupportedMessage(t, buf[o:])
        if o + 1 + ln > n:
            raise UnsupportedMessage(t, buf[o:])
        out.append({"type": t, "name": MSG.get(t, str(t)), "payload": buf[o + 1:o + 1 + ln],
                    "raw": buf[o:o + 1 + ln]})
        o += 1 + ln
    return out


def parse_reload(p):
    """Decode MSG_RELOAD_FIELD payload into compact field snapshot."""
    o = 0
    rule = p[o]
    o += 1
    players = []
    for _ in range(2):
        lp = u32(p, o)
        o += 4
        mz = []
        for _ in range(7):
            present = p[o]
            o += 1
            if present:
                mz.append({"position": p[o], "overlays": p[o + 1]})
                o += 2
            else:
                mz.append(None)
        sz = []
        for _ in range(8):
            present = p[o]
            o += 1
            if present:
                sz.append({"position": p[o]})
                o += 1
            else:
                sz.append(None)
        counts = list(p[o:o + 6])
        o += 6
        players.append({"lp": lp, "mzone": mz, "szone": sz, "counts": counts})
    n = p[o]
    o += 1
    chain = []
    for _ in range(n):
        chain.append({"code": u32(p, o), "location": info(u32(p, o + 4)),
                      "player": p[o + 8], "loc": p[o + 9], "seq": p[o + 10],
                      "desc": u32(p, o + 11)})
        o += 15
    return {"rule": rule, "players": players, "chain": chain}
