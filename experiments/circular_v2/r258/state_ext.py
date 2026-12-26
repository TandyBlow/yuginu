"""Derived counts and validation for the R25.8 state model."""
from experiments.circular_v2.r258.state_model import (
    SCHEMA, iter_cards, from_snapshot, record_owners)


class NotDefinedError(NotImplementedError):
    pass


def card_counts_by_zone(state, player):
    pl = state["players"][str(player)]
    out = {z: len(pl[z]) for z in ("hand", "mzone", "szone", "grave",
                                   "banished", "extra", "extra_faceup")}
    out["overlays"] = sum(len(e.get("overlays") or ()) for e in pl["mzone"])
    out["tokens_on_field"] = sum(1 for e in pl["mzone"] + pl["szone"]
                                 if e.get("token"))
    out["deck"] = int(pl["deck_count"])
    return out


def physical_card_count(state, player, by="controller"):
    """Unique real-card objects, excluding tokens, including overlays."""
    seen = set()
    if by == "owner" and any(e["owner_known"] for _, _, e in iter_cards(state)):
        key = lambda ps, e: str(e["owner"]) if e["owner_known"] else ps
    else:
        key = lambda ps, e: str(e["controller"]) if "controller" in e else ps
    for ps, z, e in iter_cards(state):
        if z == "overlay":
            if e.get("token"):
                continue
            fid = e.get("fid")
            if fid is None:
                fid = (e.get("code"), ps, z, id(e))
            seen.add((key(ps, e), "card", fid))
            continue
        if e.get("token"):
            continue
        fid = e.get("fid")
        if fid is None:
            fid = (e.get("code"), ps, z, e.get("sequence"))
        seen.add((key(ps, e), "card", fid))
    pl = state["players"][str(player)]
    n = sum(1 for k in seen if k[0] == str(player))
    return n + int(pl["deck_count"])


def rule_object_count(state, player, by="controller"):
    """Physical cards + tokens (tokens are rule objects, not cards)."""
    n = physical_card_count(state, player, by=by)
    pl = state["players"][str(player)]
    tok = sum(1 for e in pl["mzone"] + pl["szone"] + pl["hand"] +
              pl["grave"] + pl["banished"] + pl["extra_faceup"]
              if e.get("token"))
    tok += sum(1 for e in pl["mzone"] for o in e.get("overlays") or ()
               if o.get("token"))
    return n + tok


def available_resource_count(state, player, goal=None, model=None):
    raise NotDefinedError(
        "available resources are goal/action-model relative; use "
        "legal_action_count() from a live engine state or cap predicates")


def validate_state(state):
    errs = []
    if state.get("schema") != SCHEMA:
        errs.append("bad_schema")
    for p in ("0", "1"):
        pl = (state.get("players") or {}).get(p)
        if not isinstance(pl, dict):
            errs.append("missing_player_" + p)
            continue
        for k in ("hand", "mzone", "szone", "grave", "banished", "extra",
                  "extra_faceup", "deck_count", "lp"):
            if k not in pl:
                errs.append("missing_%s_%s" % (p, k))
    return errs


def summarize(state):
    out = {"turn": state.get("turn"), "phase": state.get("phase"),
           "active": state.get("active"), "players": {}}
    for p in ("0", "1"):
        pl = state["players"][p]
        out["players"][p] = {
            "lp": pl["lp"], "counts": card_counts_by_zone(state, p),
            "physical": physical_card_count(state, p),
            "rule_objects": rule_object_count(state, p),
            "mzone": [(e["code"], e["position"], len(e["overlays"]),
                       e["token"], e["disabled"]) for e in pl["mzone"]],
            "szone": [(e["code"], e["position"], e["disabled"])
                      for e in pl["szone"]],
            "hand": [e["code"] for e in pl["hand"]],
            "grave": [e["code"] for e in pl["grave"]],
            "extra_faceup": [e["code"] for e in pl["extra_faceup"]]}
    return out
