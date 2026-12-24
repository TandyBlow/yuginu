"""Win-condition goal system derived from public state and V2 card features."""
from ..attack_rules import attack_summary
from . import v2_features as VF
from .goals_extra import (_faceup_mz, _link_mats_cost, _synchro_ok,
                          _xyz_mats_cost, extra_gain, extra_potential,
                          feasible_extra)

GOAL_KINDS = ("battle_damage", "effect_damage", "combo", "special_victory",
              "deck_out")


def _field_attack(obs, player):
    s = attack_summary(obs, player)
    return s["cap"], s["n_attackers"]


def field_all_atk(obs, player):
    """All face-up own monsters, regardless of battle position."""
    rows = (obs.get("atkdef") or {}).get(str(player), [])
    total = 0
    for r in rows:
        pos = r.get("position", 0)
        if not (pos & 0x8):
            total += max(0, r.get("atk", 0))
    return total


def _zone_codes(obs, player, zone):
    return [c.get("code", 0) for c in obs["zones"][str(player)].get(zone, [])
            if c.get("code")]


def _own_hand_unseen(obs, player):
    return _zone_codes(obs, player, "hand")


def hand_summon_potential(obs, player):
    """Optimistic ATK from summonable hand monsters (no hidden info)."""
    normal_left = obs.get("normal_summon_activity", [0, 0])
    act = normal_left[player] if isinstance(normal_left, list) else 0
    total, bodies = 0, 0
    for code in _own_hand_unseen(obs, player):
        m, f = VF.meta(code), VF.features(code)
        if m["kind"] != "monster":
            continue
        can = f["self_ss"] or f["special_summon"]
        if not can and m["level"] <= 4 and not act:
            can = True
        if m["extra"]:
            can = False
        if can and f.get("cannot_attack"):
            can = False
        if can:
            total += m["atk_eff"]
            bodies += 1
    return total, bodies


def evaluate_goals(obs, player, ctx=None):
    """Return goals ordered by relevance; every optimistic bound is marked."""
    opp_lp = int(obs["lp"][1 - player])
    cap_info = attack_summary(obs, player)
    atk, attackers = cap_info["cap"], cap_info["n_attackers"]
    safe_atk = cap_info["safe"]
    all_atk = field_all_atk(obs, player)
    hand_atk, hand_bodies = hand_summon_potential(obs, player)
    deck_feats = getattr(ctx, "own_deck", None)
    extra_atk, extra_code = extra_potential(obs, player, deck_feats)
    visible = atk + hand_atk
    optimistic = max(visible, atk + extra_atk)
    goals = []
    goals.append({
        "kind": "battle_damage", "target": opp_lp,
        "current_bound": min(visible, opp_lp),
        "verified_lower_bound": min(safe_atk, opp_lp),
        "optimistic_upper_bound": min(max(optimistic, visible), opp_lp),
        "verified": safe_atk >= opp_lp,
        "can_finish_optimistic": optimistic >= opp_lp,
        "basis": {
            "field_atk": atk, "field_safe_atk": safe_atk,
            "field_all_atk": all_atk,
            "field_attackers": attackers,
            "attack_restrictions": {
                "player_blocked": cap_info.get("player_blocked"),
                "player_announce": cap_info.get("player_announce"),
                "monsters": [a for a in cap_info.get("attackers", [])
                             if a.get("reasons")],
            },
            "hand_atk": hand_atk, "hand_bodies": hand_bodies,
            "extra_atk": extra_atk, "extra_code": extra_code,
            "verified": "safe attack cap (runtime attack restrictions applied)",
            "optimistic": "adds unverified hand summons and extra targets",
        },
    })
    # Effect damage: only cards whose V2 text exposes damage ops are counted.
    eff_codes = [c for c in _own_hand_unseen(obs, player) +
                 _zone_codes(obs, player, "mzone")
                 if "damage" in VF.features(c).get("provisions", ())]
    eff_bound = 0
    for c in eff_codes:
        f = VF.features(c)
        if "damage" in f["provisions"]:
            eff_bound += 1000
    goals.append({
        "kind": "effect_damage", "target": opp_lp,
        "optimistic_upper_bound": min(eff_bound, opp_lp),
        "verified": False,
        "basis": {"cards": eff_codes, "assumption": "unverified damage amount"},
    })
    # Combo goal: resource count needed to reach lethal if damage not yet present.
    needed = max(0, opp_lp - optimistic)
    goals.append({
        "kind": "combo", "target": needed,
        "optimistic": needed > 0,
        "verified": False,
        "basis": {
            "needed_optimistic_damage": needed,
            "field_materials": attackers,
            "hand_cards": len(_own_hand_unseen(obs, player)),
            "note": "no hard pruning; used only as search guidance",
        },
    })
    goals.append({"kind": "special_victory", "verified": False,
                  "optimistic_upper_bound": 0,
                  "basis": {"note": "no special-victory condition detected"}})
    goals.append({"kind": "deck_out", "verified": False,
                  "optimistic_upper_bound": max(0, int(obs["deck_counts"][1 - player])),
                  "basis": {"opponent_deck_count": obs["deck_counts"][1 - player],
                            "note": "only a bound; mill not verified"}})
    order = {"battle_damage": 0, "combo": 1, "effect_damage": 2,
             "special_victory": 3, "deck_out": 4}
    goals.sort(key=lambda g: order[g["kind"]])
    return {"player": player, "opp_lp": opp_lp, "goals": goals,
            "primary": goals[0]}


def primary_goal(obs, player, ctx=None):
    return evaluate_goals(obs, player, ctx)["primary"]
