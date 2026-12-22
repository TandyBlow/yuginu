"""Unweighted resource accounting from extended snapshots and events."""
from .card_data import FILLERS
from .resource_flows import event_flows
from .resource_meta import (CardMeta, card_locations, nonfiller_positions,
                            TYPE_LINK, TYPE_XYZ, REASON_COST, REASON_EFFECT,
                            REASON_MATERIAL, REASON_RELEASE, REASON_DRAW,
                            REASON_XYZ, REASON_LINK, REASON_SYNCHRO,
                            REASON_DESTROY, ZONE_LOC, ZONE_ORDER)

__all__ = ["CardMeta", "card_locations", "nonfiller_positions",
           "event_flows", "realized_features", "DIRECTIONS", "INFO_KEYS",
           "p0_card_zones", "compact_features"]

def realized_features(initial, snap, events, meta, self_player=0):
    opp_player = 1 - self_player
    loc = card_locations(snap)
    init = card_locations(initial)
    p0 = {fid: v for fid, v in loc.items() if v["player"] == self_player}
    by_zone = {z: [] for z in ("hand", "mzone", "szone", "grave", "removed", "extra", "overlay", "deck")}
    for v in p0.values():
        by_zone[v["zone"]].append(v)
    field = snap["zones"][str(self_player)]["mzone"]
    szone = snap["zones"][str(self_player)]["szone"]
    field_codes = tuple(c["code"] for c in field)
    field_links = sum(1 for c in field if meta.get(c["code"])["type"] & TYPE_LINK)
    field_xyz = sum(1 for c in field if meta.get(c["code"])["type"] & TYPE_XYZ)
    overlay_codes = tuple(o["code"] for c in field for o in c["overlays"])
    opp = snap["zones"][str(opp_player)]
    init_opp = initial["zones"][str(opp_player)]
    flows = event_flows(events, self_player=self_player)
    activations = sorted({(k[1], k[2], k[3]) for k in flows["activations_by_key"]
                          if k[0] == self_player})
    init_pos = nonfiller_positions(initial, self_player)
    now_pos = nonfiller_positions(snap, self_player)
    accessed = {code for code, zones in init_pos.items()
                if set(zones) <= {"deck", "extra"} and now_pos.get(code) != zones}
    moved = {code for code, zones in init_pos.items()
             if now_pos.get(code) != zones}
    hand = snap["zones"][str(self_player)]["hand"]
    current_turn = snap["turn_count"]
    dyn = snap["dyn_effects"]
    on_field_fids = {str(fid) for fid, v in p0.items() if v["zone"] in ("mzone", "szone")}
    dyn_cur = sum(1 for fid, rows in dyn.items()
                  if fid in on_field_fids and any(r[4] == current_turn for r in rows))
    return {
        "turn": snap["turn_count"], "phase": snap["phase"],
        "hand_count": len(hand), "hand_net": len(hand) - len(initial["zones"][str(self_player)]["hand"]),
        "hand_codes": tuple(c["code"] for c in hand),
        "field_monsters": len(field), "field_codes": field_codes,
        "field_links": field_links, "field_xyz": field_xyz,
        "szone_count": len(szone), "szone_codes": tuple(c["code"] for c in szone),
        "grave_count": len(by_zone["grave"]),
        "grave_codes": tuple(sorted(v["code"] for v in by_zone["grave"])),
        "removed_count": len(by_zone["removed"]),
        "removed_codes": tuple(sorted(v["code"] for v in by_zone["removed"])),
        "extra_count": len(snap["zones"][str(self_player)]["extra"]),
        "extra_codes": tuple(sorted(c["code"] for c in snap["zones"][str(self_player)]["extra"])),
        "overlay_material_count": len(overlay_codes),
        "overlay_codes": tuple(overlay_codes),
        "deck_count": len(snap["deck_order"][self_player]),
        "lp": snap["lp"][self_player], "lp_cost": initial["lp"][self_player] - snap["lp"][self_player],
        "normal_summon_used": snap["normal_summon_activity"][self_player],
        "normal_summon_available": 1 if snap["normal_summon_activity"][self_player] == 0 else 0,
        "activity": tuple(snap["activity"][self_player]),
        "restriction_count": sum(1 for v in snap["restrictions"][str(self_player)].values() if v),
        "restrictions": snap["restrictions"][str(self_player)],
        "opp_hand_count": len(opp["hand"]), "opp_field_monsters": len(opp["mzone"]),
        "opp_szone_count": len(opp["szone"]),
        "opp_grave_count": len(opp["grave"]), "opp_removed_count": len(opp["removed"]),
        "opponent_hand_lost": max(0, len(init_opp["hand"]) - len(opp["hand"])),
        "opponent_field_lost": max(0, len(init_opp["mzone"]) + len(init_opp["szone"])
                                   - len(opp["mzone"]) - len(opp["szone"])),
        "opponent_grave_gained": max(0, len(opp["grave"]) - len(init_opp["grave"])),
        "negated_effects": flows["negated"],
        "distinct_cards_accessed": len(accessed),
        "distinct_cards_moved": len(moved),
        "activated": tuple(activations), "activation_count": len(activations),
        "dynamic_effects_current_turn": dyn_cur,
        "dynamic_effects_total": sum(len(rows) for rows in dyn.values()),
        "draw_count": flows["draw"][0], "opp_draw_count": flows["draw"][1],
        "pay_lp_total": flows["pay_lp"][0],
        "search_count": flows["search"], "mill_count": flows["mill"],
        "revive_count": flows["revive"], "extra_summon_count": flows["extra_summon"],
        "hand_summon_count": flows["hand_summon"],
        "cost_move_count": flows["cost_moves"], "effect_move_count": flows["effect_moves"],
        "material_move_count": flows["material_moves"],
        "overlay_attach_count": flows["overlay_attach"],
        "overlay_detach_count": flows["overlay_detach"],
        "opponent_activation_count": flows["opponent_activations"],
        "opponent_loss_events": flows["opponent_losses"],
    }


DIRECTIONS = {
    "hand_count": 1,
    "field_monsters": 1,
    "field_links": 1,
    "szone_count": 1,
    "overlay_material_count": 1,
    "normal_summon_available": 1,
    "lp": 1,
    "distinct_cards_accessed": 1,
    "opponent_hand_lost": 1,
    "opponent_field_lost": 1,
    "negated_effects": 1,
    "restriction_count": -1,
}

# Information-only coordinates (not used for dominance).
INFO_KEYS = (
    "grave_count", "removed_count", "extra_count", "deck_count", "lp_cost",
    "hand_net", "activation_count", "draw_count", "search_count", "mill_count",
    "revive_count", "extra_summon_count", "hand_summon_count", "cost_move_count",
    "effect_move_count", "material_move_count", "overlay_attach_count",
    "overlay_detach_count", "opponent_activation_count", "opponent_loss_events",
    "opponent_grave_gained", "dynamic_effects_current_turn", "dynamic_effects_total",
)


def p0_card_zones(snap, self_player=0):
    zone_code = {"hand": 1, "mzone": 2, "szone": 3, "grave": 4, "removed": 5,
                 "extra": 6, "overlay": 7, "deck": 8}
    out = []
    z = snap["zones"][str(self_player)]
    for name in ZONE_ORDER:
        for c in z[name]:
            if c["code"] not in FILLERS:
                out.append((c["code"], zone_code[name], 0))
        if name == "mzone":
            for c in z[name]:
                for o in c["overlays"]:
                    if o["code"] not in FILLERS:
                        out.append((o["code"], 7, c["code"]))
    for c in snap["deck_order"][self_player]:
        if c["code"] not in FILLERS:
            out.append((c["code"], 8, 0))
    return tuple(sorted(out))


def compact_features(f):
    out = {k: f[k] for k in DIRECTIONS}
    out.update({k: f[k] for k in INFO_KEYS})
    out["activated"] = list(f["activated"])
    out["hand_codes"] = list(f["hand_codes"])
    out["field_codes"] = list(f["field_codes"])
    out["szone_codes"] = list(f["szone_codes"])
    out["grave_codes"] = list(f["grave_codes"])
    out["removed_codes"] = list(f["removed_codes"])
    out["overlay_codes"] = list(f["overlay_codes"])
    return out
