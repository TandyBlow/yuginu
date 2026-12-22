"""Deterministic scenario specs and field-setup Lua."""
from .card_data import (CIRC, SIGMA, DIA, FACT, DAL, SPLASH, HEAT, RIBO, LAP,
                        FILLERS, DDCROW, MST)


def _fillers(n, start=0):
    return [FILLERS[(start + i) % len(FILLERS)] for i in range(n)]


def make_scenario(name="base", remove=None, seed=7, opp="passive"):
    hand_special = [CIRC] if remove != CIRC else []
    deck_special = [c for c in (SIGMA, DIA, FACT) if c != remove]
    extra = [c for c in (DAL, SPLASH, HEAT, RIBO, LAP) if c != remove]
    hand = hand_special + _fillers(5 - len(hand_special), 0)
    deck = deck_special + _fillers(35 - len(deck_special), 4)
    spec = {
        "name": name, "seed": seed, "remove": remove,
        "hand": hand, "deck": deck, "extra": extra,
        "opp_hand": [], "opp_mzone": [], "opp_szone": [],
        "opp_deck": _fillers(40, 0),
        "opp_policy": {"mode": opp},
        "forbidden": set(FILLERS),
    }
    if opp == "send":
        spec["opp_hand"] = _fillers(2, 1)
        spec["opp_mzone"] = [{"code": FILLERS[1], "position": 1, "sequence": 0}]
        spec["opp_szone"] = [{"code": MST, "position": 0x0A, "sequence": 0}]
    elif opp == "negate":
        spec["opp_hand"] = [DDCROW] + _fillers(1, 2)
        spec["opp_mzone"] = [{"code": FILLERS[1], "position": 1, "sequence": 0}]
        spec["opp_szone"] = [{"code": MST, "position": 0x0A, "sequence": 0}]
        spec["opp_policy"] = {"mode": "negate", "chain_code": DDCROW,
                              "need_chain": LAP, "target_code": FACT}
    return spec


def setup_lua(spec):
    sp = int(spec.get("self_player", 0))
    op = 1 - sp
    lines = ["Debug.ReloadFieldBegin(0)",
             f"Debug.SetPlayerInfo({sp},{int(spec.get('lp', 8000))},0,0)",
             f"Debug.SetPlayerInfo({op},{int(spec.get('opp_lp', 8000))},0,0)"]

    def add(c, owner, ctrl, loc, seq, pos):
        lines.append(f"Debug.AddCard({c},{owner},{ctrl},{loc},{seq},{pos})")

    for i, c in enumerate(spec["hand"]):
        add(c, sp, sp, 0x02, i, 0x0A)
    for i, c in enumerate(spec["deck"]):
        add(c, sp, sp, 0x01, i, 0x08)
    for i, c in enumerate(spec["extra"]):
        add(c, sp, sp, 0x40, i, 0x08)
    for i, e in enumerate(spec.get("mzone", ())):
        add(e["code"], sp, sp, 0x04, e["sequence"], e.get("position", 0x01))
    for i, e in enumerate(spec.get("szone", ())):
        add(e["code"], sp, sp, 0x08, e["sequence"], e.get("position", 0x0A))
    for i, e in enumerate(spec.get("fzone", ())):
        add(e["code"], sp, sp, 0x100, e["sequence"], e.get("position", 0x04))
    for i, e in enumerate(spec.get("grave", ())):
        if isinstance(e, dict):
            add(e["code"], sp, sp, 0x10, e["sequence"], e.get("position", 0x08))
        else:
            add(e, sp, sp, 0x10, i, 0x08)
    for i, c in enumerate(spec["opp_deck"]):
        add(c, op, op, 0x01, i, 0x08)
    for i, c in enumerate(spec.get("opp_extra", ())):
        add(c, op, op, 0x40, i, 0x08)
    for i, c in enumerate(spec["opp_hand"]):
        add(c, op, op, 0x02, i, 0x0A)
    for e in spec["opp_mzone"]:
        add(e["code"], op, op, 0x04, e["sequence"], e["position"])
    for e in spec["opp_szone"]:
        add(e["code"], op, op, 0x08, e["sequence"], e["position"])
    for i, e in enumerate(spec.get("opp_grave", ())):
        if isinstance(e, dict):
            add(e["code"], op, op, 0x10, e["sequence"], e.get("position", 0x08))
        else:
            add(e, op, op, 0x10, i, 0x08)
    lines.append("Debug.ReloadFieldEnd()")
    return "\n".join(lines).encode()
