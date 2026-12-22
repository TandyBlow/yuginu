"""Event-flow counters from engine events."""
from .resource_meta import (REASON_COST, REASON_EFFECT, REASON_MATERIAL,
                            REASON_RELEASE, REASON_DRAW, REASON_XYZ,
                            REASON_LINK, REASON_SYNCHRO)


def event_flows(events, self_player=0):
    opp = 1 - self_player
    out = {
        "draw": [0, 0], "pay_lp": [0, 0], "activations": [],
        "activations_by_key": {}, "opponent_activations": 0,
        "negated": 0, "random": 0,
        "mill": 0, "search": 0, "revive": 0, "hand_summon": 0, "extra_summon": 0,
        "normal_summon_events": 0, "special_summon_events": 0,
        "cost_moves": 0, "effect_moves": 0, "material_moves": 0, "release_moves": 0,
        "overlay_attach": 0, "overlay_detach": 0, "banish": 0,
        "opponent_losses": 0, "opponent_hand_losses": 0, "opponent_field_losses": 0,
        "move_events": 0,
    }
    turn = 1
    for e in events:
        k = e["kind"]
        if k == "new_turn":
            turn += 1
        elif k == "draw":
            idx = 0 if e["player"] == self_player else 1
            out["draw"][idx] += e.get("count", 0)
        elif k == "pay_lp":
            idx = 0 if e["player"] == self_player else 1
            out["pay_lp"][idx] += e.get("amount", 0)
        elif k == "chain_activate":
            key = (e["controller"], e["code"], e["desc_code"], e["desc_index"])
            out["activations"].append({"turn": turn, "key": key,
                                       "location": e["location"], "sequence": e["sequence"]})
            out["activations_by_key"][key] = out["activations_by_key"].get(key, 0) + 1
            if e["controller"] == opp:
                out["opponent_activations"] += 1
        elif k in ("chain_negated", "chain_disabled"):
            out["negated"] += 1
        elif k in ("random_selected", "rng"):
            out["random"] += 1
        elif k == "move":
            out["move_events"] += 1
            fr, to, reason = e["from"], e["to"], e["reason"]
            fl, tl, fp = fr["location"], to["location"], fr["player"]
            if fl & 0x80:
                out["overlay_detach"] += 1
            if tl & 0x80:
                out["overlay_attach"] += 1
            if fl == 1 and tl == 16:
                out["mill"] += 1
            if fl == 1 and tl == 2:
                if reason & REASON_DRAW:
                    pass
                else:
                    out["search"] += 1
            if fl == 16 and tl in (4, 8):
                out["revive"] += 1
            if fl == 2 and tl == 4:
                out["hand_summon"] += 1
            if fl == 64 and tl in (4, 8):
                out["extra_summon"] += 1
            if tl in (4, 8) and not (fl & 0x80):
                if reason & REASON_SYNCHRO or reason & REASON_XYZ or reason & REASON_LINK:
                    out["special_summon_events"] += 1
            if fl in (4, 8) and tl == 16:
                if reason & REASON_COST:
                    out["cost_moves"] += 1
                elif reason & (REASON_MATERIAL | REASON_XYZ | REASON_LINK | REASON_SYNCHRO):
                    out["material_moves"] += 1
                elif reason & REASON_RELEASE:
                    out["release_moves"] += 1
                elif reason & REASON_EFFECT:
                    out["effect_moves"] += 1
            if tl == 32 and fl in (4, 8, 16, 2):
                out["banish"] += 1
            if fp == opp and fl in (2, 4, 8) and tl in (16, 32):
                out["opponent_losses"] += 1
                if fl == 2:
                    out["opponent_hand_losses"] += 1
                else:
                    out["opponent_field_losses"] += 1
    return out


