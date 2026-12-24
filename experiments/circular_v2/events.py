"""Compact event extraction from decoded engine messages."""
from collections import Counter
from .native_protocol import MSG, info, u32


def parse_events(messages):
    out = []
    for m in messages:
        t, p = m["type"], m["payload"]
        if t == 70 and len(p) >= 15:
            desc = u32(p, 11)
            out.append({"kind": "chain_activate", "code": u32(p, 0),
                        "info": info(u32(p, 4)), "controller": p[8],
                        "location": p[9], "sequence": p[10], "desc": desc,
                        "desc_code": desc >> 4, "desc_index": desc & 15})
        elif t == 50 and len(p) >= 16:
            out.append({"kind": "move", "code": u32(p, 0),
                        "from": info(u32(p, 4)), "to": info(u32(p, 8)),
                        "reason": u32(p, 12)})
        elif t == 54 and len(p) >= 8:
            out.append({"kind": "set", "code": u32(p, 0), "info": info(u32(p, 4))})
        elif t == 90 and len(p) >= 2:
            n = p[1]
            codes = [u32(p, 2 + 4 * i) for i in range(n) if len(p) >= 2 + 4 * (i + 1)]
            out.append({"kind": "draw", "player": p[0], "count": n, "codes": codes})
        elif t == 100 and len(p) >= 5:
            out.append({"kind": "pay_lp", "player": p[0], "amount": u32(p, 1)})
        elif t in (60, 62) and len(p) >= 8:
            out.append({"kind": "summoning" if t == 60 else "spsummoning",
                        "code": u32(p, 0), "info": info(u32(p, 4))})
        elif t == 61:
            out.append({"kind": "summoned"})
        elif t == 63:
            out.append({"kind": "spsummoned"})
        elif t == 75:
            out.append({"kind": "chain_negated", "payload": p.hex()})
        elif t == 76:
            out.append({"kind": "chain_disabled", "payload": p.hex()})
        elif t == 73:
            out.append({"kind": "chain_solved", "payload": p.hex()})
        elif t == 74:
            out.append({"kind": "chain_end"})
        elif t == 40 and len(p) >= 1:
            out.append({"kind": "new_turn", "player": p[0]})
        elif t == 41 and len(p) >= 2:
            out.append({"kind": "new_phase", "raw": p.hex()})
        elif t == 81:
            out.append({"kind": "random_selected", "payload": p.hex()})
        elif t in (130, 131, 132):
            out.append({"kind": "rng", "msg": t, "payload": p.hex()})
        elif t == 110 and len(p) >= 8:
            out.append({"kind": "attack", "attacker": info(u32(p, 0)),
                        "target": info(u32(p, 4)) if u32(p, 4) else None})
        elif t == 111 and len(p) >= 26:
            out.append({"kind": "battle",
                        "attacker": info(u32(p, 0)), "attacker_atk": u32(p, 4),
                        "attacker_def": u32(p, 8), "attacker_destroyed": bool(p[12]),
                        "target": info(u32(p, 13)) if u32(p, 13) else None,
                        "target_atk": u32(p, 17), "target_def": u32(p, 21),
                        "target_destroyed": bool(p[25])})
        elif t == 91 and len(p) >= 5:
            out.append({"kind": "damage", "player": p[0], "amount": u32(p, 1)})
        elif t == 92 and len(p) >= 5:
            out.append({"kind": "recover", "player": p[0], "amount": u32(p, 1)})
        elif t == 94 and len(p) >= 5:
            out.append({"kind": "lpupdate", "player": p[0], "lp": u32(p, 1)})
        elif t == 5 and len(p) >= 2:
            out.append({"kind": "win", "player": p[0], "reason": p[1]})
        elif t == 112:
            out.append({"kind": "attack_disabled"})
        elif t == 113:
            out.append({"kind": "damage_step_start"})
        elif t == 114:
            out.append({"kind": "damage_step_end"})
        elif t == 56 and len(p) >= 4:
            out.append({"kind": "field_disabled", "raw": p.hex()})
        elif t == 53 and len(p) >= 9:
            out.append({"kind": "pos_change", "code": u32(p, 0),
                        "info": info(u32(p, 4)), "position": p[8]})
    return out


def chain_activations(events):
    return [e for e in events if e["kind"] == "chain_activate"]


def has_activation(events, code=None, desc_code=None):
    for e in chain_activations(events):
        if code is not None and e["code"] != code:
            continue
        if desc_code is not None and e["desc_code"] != desc_code:
            continue
        return True
    return False


def move_to_grave(events):
    return [e for e in events if e["kind"] == "move" and e["to"]["location"] == 0x10]


def negated_events(events):
    return [e for e in events if e["kind"] in ("chain_negated", "chain_disabled")]


def action_history(events):
    """Current-turn and total activation/action counts for state identity."""
    turn, total = Counter(), Counter()
    for e in events:
        k = e["kind"]
        if k == "new_turn":
            turn = Counter()
            continue
        if k == "chain_activate":
            key = ("chain", e["controller"], e["code"], e["desc_code"], e["desc_index"])
        elif k in ("summoning", "spsummoning"):
            i = e["info"]
            key = ("summon", k, e["code"], i["player"], i["location"], i["sequence"])
        elif k == "set":
            i = e["info"]
            key = ("set", e["code"], i["player"], i["location"], i["sequence"])
        else:
            continue
        turn[key] += 1
        total[key] += 1
    return tuple(sorted(turn.items())), tuple(sorted(total.items()))
