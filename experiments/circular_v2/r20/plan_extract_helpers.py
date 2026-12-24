"""Helpers for extracting parametric plans from traced routes."""
from .plan_model import loc_name

VIEWER = 1


def _gc_role_map(tactic):
    """Map route step -> surviving generic-cost role after db_fix dedup."""
    cl = (tactic.get("clauses") or [tactic])[0]
    hm = {int(k): int(v) for k, v in (cl.get("hand_min") or {}).items()}
    roles = list(cl.get("hand_roles") or [])
    gcs = list((tactic.get("resources") or {}).get("generic_costs") or [])
    out, ri = {}, 0
    for gc in gcs:
        need = int(gc.get("need", 1))
        chosen = [int(c) for c in (gc.get("chosen_codes") or [])]
        covered = min(need, sum(1 for c in chosen if hm.get(c, 0) > 0))
        if need - covered > 0 and ri < len(roles):
            out[int(gc.get("step"))] = roles[ri]
            ri += 1
    return out


def _compact_events(evs):
    out, produces = [], []
    for e in evs or []:
        k = e.get("kind")
        if k == "move":
            out.append({"kind": k, "code": e.get("code"), "from": e.get("from"),
                        "to": e.get("to")})
            to = e.get("to") or {}
            if to.get("player") == VIEWER and to.get("location") in (2, 4, 8):
                produces.append(int(e.get("code", 0)))
        elif k in ("summoning", "spsummoning", "set", "chain_activate"):
            out.append({"kind": k, "code": e.get("code"),
                        "controller": e.get("controller")})
            if e.get("controller") in (None, VIEWER) or k != "chain_activate":
                if e.get("code"):
                    produces.append(int(e["code"]))
        elif k == "damage":
            out.append({"kind": k, "player": e.get("player"),
                        "amount": e.get("amount")})
        elif k == "attack":
            out.append({"kind": k, "attacker": e.get("attacker"),
                        "target": e.get("target")})
        elif k == "draw" and e.get("player") == VIEWER:
            for c in e.get("codes") or []:
                produces.append(int(c))
            out.append({"kind": k, "player": VIEWER, "count": e.get("count")})
    return out[:8], sorted(set(produces))


def _relation_hint(prompt, refs, viewer_ops, i, events):
    if prompt in ("SELECT_CARD", "SELECT_TRIBUTE", "SELECT_RELEASE",
                  "SELECT_SUM", "SELECT_UNSELECT_CARD"):
        locs = {r.get("location") for r in refs}
        if 2 in locs:
            return "hand_cost_or_target"
        if locs & {4, 8}:
            for j in range(i + 1, min(len(viewer_ops), i + 4)):
                nxt = viewer_ops[j]
                lab = nxt.get("label", "")
                if nxt.get("pt") in ("SELECT_IDLECMD",) and (
                        lab.startswith("spsummon:") and ":64:" in lab):
                    return "material"
                if nxt.get("pt") == "SELECT_CARD" and lab.startswith("select:"):
                    continue
            if any(e.get("kind") == "move" and
                   (e.get("to") or {}).get("location") in (16, 32)
                   for e in events or []):
                return "material_or_cost"
            return "field_target"
        if locs == {1}:
            return "search_target"
        if 0 in {r.get("player") for r in refs}:
            return "opponent_target"
    if prompt in ("SELECT_PLACE",):
        return "place_zone"
    if prompt in ("SELECT_POSITION",):
        return "position"
    if prompt == "SELECT_CHAIN":
        return "chain_response"
    if prompt in ("SELECT_EFFECTYN", "SELECT_YESNO", "SELECT_OPTION"):
        return "optional_choice"
    if prompt == "SELECT_BATTLECMD":
        return "battle_command"
    if prompt == "SELECT_IDLECMD":
        return "idle_command"
    return "action"


def _var_name(card, viewer):
    loc = card.get("loc", card.get("location"))
    code = card.get("code")
    if loc == 2:
        return f"hand:{code}"
    if loc == 1:
        return f"deck:{code}"
    if loc == 64:
        return f"extra:{code}"
    if loc == 16:
        return f"grave:{code}"
    return f"field:{loc_name(loc)}:{code}"
