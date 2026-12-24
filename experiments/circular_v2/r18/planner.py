"""V2 reverse resource planning: from lethal damage to materials/actions."""
from . import goals as G
from . import heuristic as H
from . import v2_features as VF


def _own_extra_codes(obs, player, ctx):
    codes = [c.get("code") for c in obs["zones"][str(player)].get("extra", [])
             if c.get("code")]
    if codes:
        return codes
    deck = getattr(ctx, "own_deck", None)
    return list(deck.get("extra", [])) if deck else []


def reverse_plan(obs, player, ctx=None):
    """Return ordered plan steps with resource provenance (optimistic)."""
    goal = G.evaluate_goals(obs, player, ctx)
    primary = goal["primary"]
    opp_lp = goal["opp_lp"]
    atk, attackers = G._field_attack(obs, player)
    mz = G._faceup_mz(obs, player)
    levels = [VF.meta(c["code"])["level"] for c in mz]
    hand_codes = G._own_hand_unseen(obs, player)
    gy_codes = [c.get("code") for c in obs["zones"][str(player)].get("grave", [])
                if c.get("code")]
    extra = _own_extra_codes(obs, player, ctx)
    needed = max(0, opp_lp - atk)
    steps = []
    if needed == 0:
        steps.append({"step": "battle_phase", "priority": 100,
                      "reason": "field ATK already reaches opponent LP"})
    # Reverse from extra targets: find highest-ATK feasible target.
    best = None
    for cid in extra:
        m = VF.meta(cid)
        if m["kind"] != "monster" or m["atk_eff"] <= 0:
            continue
        need_mats = 2
        feasible = False
        if m["link"]:
            need_mats = max(1, m["level"])
            feasible = len(mz) >= 2 and (m["level"] <= len(mz) + 1)
        elif m["xyz"]:
            feasible = any(levels.count(v) >= 2 for v in set(levels))
        elif m["synchro"]:
            feasible = len(mz) >= 2 and sum(levels) >= m["level"] + 1
        if feasible and m["atk_eff"] >= needed:
            if best is None or m["atk_eff"] > best[1]["atk_eff"]:
                best = (cid, m, need_mats)
    if best:
        cid, m, need_mats = best
        steps.append({
            "step": "summon_extra_target", "priority": 90, "card": cid,
            "name": m["name"], "atk": m["atk_eff"], "needed_mats": need_mats,
            "feasible_optimistic": True,
            "reason": "extra ATK >= remaining LP under material estimate",
        })
    # Resource gaps.
    summonable = [c for c in hand_codes if VF.features(c)["special_summon"]
                  or (VF.meta(c)["kind"] == "monster" and
                      VF.meta(c)["level"] <= 4)]
    searchers = [c for c in hand_codes if VF.features(c)["search"]]
    revivers = [c for c in gy_codes if VF.features(c)["special_summon"]
                or VF.features(c)["revive"]]
    if len(mz) < 2 and not summonable:
        if searchers:
            steps.append({"step": "search_body", "priority": 80,
                          "cards": searchers,
                          "reason": "need materials; searchable bodies"})
        elif any(VF.features(c)["draw"] for c in hand_codes):
            steps.append({"step": "draw_cards", "priority": 75,
                          "reason": "need materials; draw effects in hand"})
    if summonable:
        steps.append({"step": "summon_bodies", "priority": 70,
                      "cards": summonable,
                      "reason": "hand monsters can become field ATK"})
    if revivers:
        steps.append({"step": "revive_bodies", "priority": 65,
                      "cards": revivers,
                      "reason": "GY monsters with special summon provisions"})
    if not steps:
        steps.append({"step": "build_board", "priority": 50,
                      "needed_damage": needed,
                      "reason": "no verified reachable target; explore"})
    steps.sort(key=lambda s: -s["priority"])
    return {
        "goal": primary, "opp_lp": opp_lp, "field_atk": atk,
        "needed_damage": needed, "steps": steps,
        "provenance": {
            "hand": hand_codes, "grave": gy_codes, "extra": extra,
            "v2_source": "index_v2 provision/requirement atoms",
        },
    }


def plan_choice_bonus(prompt, legal, obs, player, ctx=None):
    """Bonus per legal choice for plan-guided search (same length as legal)."""
    name = prompt.get("name", "")
    plan = reverse_plan(obs, player, ctx) if obs else {"steps": []}
    step_kinds = {s["step"] for s in plan["steps"]}
    wanted = set()
    for s in plan["steps"]:
        wanted.update(s.get("cards") or [])
        if s.get("card"):
            wanted.add(s["card"])
    bonuses, reasons = [], []
    for c in legal:
        label = c["label"]
        codes = [x.get("code", 0) for x in (c.get("cards") or [])]
        bonus = 0.0
        why = ""
        if name == "SELECT_IDLECMD":
            pref = label.split(":", 1)[0]
            if "battle_phase" in step_kinds and pref == "to_bp":
                bonus += 500.0
                why = "plan:battle_phase"
            elif pref in ("spsummon", "summon") and "summon_bodies" in step_kinds:
                bonus += 120.0 + (VF.meta(codes[0])["atk_eff"] if codes else 0) / 50.0
                why = "plan:summon_bodies"
            elif pref == "activate" and codes and (
                    codes[0] in wanted or
                    VF.features(codes[0]).get("search") or
                    VF.features(codes[0]).get("draw")):
                bonus += 90.0
                why = "plan:activate_resource"
        elif name == "SELECT_CARD":
            for x in codes:
                if x in wanted:
                    bonus += 150.0
                    why = "plan:wanted_card"
                bonus += H.choice_utility(x, ctx) * 0.2
        elif name == "SELECT_SUM":
            bonus += sum(H.choice_utility(x, ctx) for x in codes) * 0.5
            why = "plan:material_utility"
        elif name == "SELECT_PLACE":
            if label.startswith("place:"):
                cell = label.split(":", 1)[1].split(",")[0].split("/")
                if len(cell) == 3 and cell[0] == str(player):
                    seq = int(cell[2])
                    if seq == 2:
                        bonus += 40.0
                        why = "plan:center"
                    elif seq in (5, 6):
                        bonus += 25.0
                        why = "plan:emz"
        elif name == "SELECT_BATTLECMD" and label.startswith("attack:") and (
                "battle_phase" in step_kinds):
            bonus += 300.0
            why = "plan:finish_attack"
        elif name == "SELECT_CHAIN" and label.startswith("chain:"):
            if codes and VF.features(codes[0]).get("chain_negate"):
                bonus -= 80.0
                why = "plan:avoid_self_negate"
        bonuses.append(bonus)
        reasons.append(why)
    return bonuses, reasons, plan
