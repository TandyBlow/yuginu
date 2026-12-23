"""Resource-change checks for target effect outcomes."""

def _ops_check(outcomes, target, ev_full, act_i, init, fin, lp0, lp1):
    after = ev_full[act_i + 1:] if act_i is not None else []
    moves = [e for e in after if e.get("kind") == "move"]
    detail = []
    ops = [o for o in (outcomes or ()) if isinstance(o, dict)]
    for o in ops:
        op = o.get("op")
        if op in ("event", "capability", "targets_card", "set_szone",
                  "onfield_monster", "set_szones"):
            continue
        owner = o.get("target_owner")
        side = "1" if owner in ("opponent", "opp") else "0"
        locs = ("hand", "mzone", "szone", "fzone")
        dec = {k: init[side][k] - fin[side][k] for k in locs}
        moved_out = sum(1 for e in moves
                        if (e.get("from") or {}).get("player") == int(side)
                        and (e.get("from") or {}).get("location") in (2, 4, 8)
                        and (e.get("to") or {}).get("location") in (16, 32))
        ok = False
        if op == "destroy":
            ok = any(v > 0 for v in dec.values()) or moved_out > 0
        elif op in ("control_change", "control_swap"):
            ok = any((e.get("from") or {}).get("player") !=
                     (e.get("to") or {}).get("player") for e in moves)
        elif op == "damage":
            ok = (lp0 != lp1)
        elif op == "recover":
            ok = (lp0 != lp1)
        elif op in ("banish", "send_to_grave", "send_to_grave_hand",
                    "mill", "send_deck_to_grave"):
            ok = (fin[side]["grave"] + fin[side]["removed"]
                  > init[side]["grave"] + init[side]["removed"]) or \
                any((e.get("to") or {}).get("location") in (16, 32)
                    for e in moves)
        elif op in ("special_summon", "special_summon_to_opponent",
                    "create_token", "token"):
            ok = (fin["0"]["mzone"] + fin["1"]["mzone"] >
                  init["0"]["mzone"] + init["1"]["mzone"]) or \
                any((e.get("to") or {}).get("location") in (4, 8)
                    for e in moves)
        elif op in ("draw", "search", "to_hand", "return_to_hand"):
            ok = any((e.get("to") or {}).get("location") == 2 for e in moves)
        elif op in ("change_position", "flip"):
            ok = any((e.get("from") or {}).get("code") is None and
                     (e.get("from") or {}).get("position") !=
                     (e.get("to") or {}).get("position") for e in moves) or \
                any((e.get("from") or {}).get("position") !=
                    (e.get("to") or {}).get("position") for e in moves
                    if (e.get("from") or {}).get("player") ==
                    (e.get("to") or {}).get("player"))
        elif op in ("banish_", "return_to_deck"):
            ok = any((e.get("to") or {}).get("location") in (1, 32)
                     for e in moves)
        else:
            detail.append({"op": op, "checked": False})
            continue
        detail.append({"op": op, "owner": owner, "ok": bool(ok),
                       "opp_decrease": dec if side == "1" else None,
                       "moved_out": moved_out})
    return detail


def _fallback_change(init, fin, lp0, lp1, target, ev_full, act_i):
    if lp0 != lp1:
        return True, "lp_changed"
    for side in ("0", "1"):
        for loc in ("hand", "mzone", "szone"):
            if init[side][loc] != fin[side][loc]:
                return True, "zone_changed_%s_%s" % (side, loc)
    after = ev_full[act_i + 1:] if act_i is not None else []
    extra = sum(1 for e in after if e.get("kind") == "move"
                and e.get("code") != target
                and (e.get("to") or {}).get("location") in (16, 32))
    if extra > 0:
        return True, "other_cards_moved_to_grave_or_removed"
    return False, "no_effect_change"


