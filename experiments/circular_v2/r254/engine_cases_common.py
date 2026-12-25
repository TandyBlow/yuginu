"""Shared helpers for R25.4 real-engine scenario cases."""
from . import paths as P

FILL = 89631139
FF = 38339996
FIGHTER = 64612053
MILL = 85087012
REINFORCE = 32807846
AIRMAN = 40044918
LUOCHAN = 29302858
JIAOLONG = 9091064
LOVE = 29280200
GHOST = 14558128
GHOST_BASE = 14558127
G = 23434538


def vs_deck():
    return P.R23_DECKS / "vs.ydk"


def codes(res, kind="chain_activate"):
    return [e.get("code") for e in res.get("events") or ()
            if e.get("kind") == kind]


def draw_cards(res):
    return sum(int(e.get("count") or 0) for e in res.get("events") or ()
               if e.get("kind") == "draw")


def trace_labels(res, prompt=None, player=None):
    return [t.get("labels") or [] for t in res.get("trace") or ()
            if (prompt is None or t.get("prompt") == prompt)
            and (player is None or t.get("player") == player)]


def trace_chosen(res, prompt=None):
    return [t.get("chosen") for t in res.get("trace") or ()
            if prompt is None or t.get("prompt") == prompt]


def idle_labels_after(res, marker):
    seen, out = False, []
    for t in res.get("trace") or ():
        ch = t.get("chosen")
        if ch is not None and str(ch).startswith(marker):
            seen = True
        if seen and t.get("prompt") == "SELECT_IDLECMD" and \
                t.get("player") == 0:
            out.append(t.get("labels") or [])
    return out


def rec(cid, res, checks):
    return {"id": cid, "ok": bool(res.get("ok")), "checks": checks,
            "unused_script": res.get("unused_script"),
            "zones": res.get("zones"), "events": res.get("events"),
            "trace": res.get("trace"), "hand_sent": res.get("hand_sent"),
            "opp_hand_sent": res.get("opp_hand_sent"),
            "opp_mzone_sent": res.get("opp_mzone_sent"),
            "error": res.get("error")}


def ff_chain_script():
    return [
        {"name": "SELECT_IDLECMD", "player": 0, "pass": True},
        {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c85087012"},
        {"name": "ANNOUNCE_NUMBER", "prefix": "number_option:"},
        {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c38339996"},
        {"name": "SELECT_CARD", "prefix": "select:c64612053"},
        {"name": "SELECT_PLACE", "prefix": "place:0/"},
        {"name": "SELECT_POSITION", "prefix": "position:1"},
        {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c32807846"},
        {"name": "SELECT_EFFECTYN", "prefix": "yes:c64612053"},
        {"name": "SELECT_CARD", "prefix": "select:"},
    ]


def ff_chain_hand():
    return [FF, FILL, FILL, FILL, FILL]


def ff_chain_opp():
    return ([REINFORCE, AIRMAN, FILL, FILL, FILL],
            [FILL] * 28 + [AIRMAN] * 6 + [10045474] * 6)


def reveal_e3_script():
    return [
        {"name": "SELECT_IDLECMD", "player": 0,
         "exact": "activate:c29302858:4:0:d468845729", "note": "luochan_e3"},
        {"name": "SELECT_CARD", "prefix": "select:c38339996",
         "note": "reveal_fire"},
    ]
