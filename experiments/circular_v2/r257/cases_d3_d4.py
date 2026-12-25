"""Real-engine cases D3 (Heatsoul LP trade) and D4 (超阶乘 full sequence)."""
from experiments.circular_v2.r257 import cases_common as C

BE = 89631139
VAN = 13090893


def _d3_checks(lp):
    def f(res, rec):
        ev = res.get("events") or ()
        return {
            "pay_lp_1000": any(e.get("kind") == "pay_lp" and e.get("amount") == 1000
                               for e in ev),
            "draw_1": sum(1 for e in ev if e.get("kind") == "draw") == 1,
            "final_lp": rec["final_state"]["lp"][0] == max(0, lp - 1000),
            "extra_summoned": any(e.get("kind") == "spsummoned" for e in ev) == (lp <= 2000),
            "self_loss": (1 in C.win_players(res)) == (lp == 1000)}
    return f


def run_d3():
    deck = C.make_deck([61245672, 20455229, 14812471, 88021907, 85692042],
                       extra=[14812471, 88021907, 85692042])
    mz = [{"code": 61245672, "position": 1, "sequence": 0}]
    script = [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c61245672:4:0"}]
    out = {}
    for lp, tag in ((8000, "lp8000_draw"), (1500, "lp1500_extrasummon"),
                    (1000, "lp1000_selfloss")):
        name = "d3_heatsoul_" + tag
        _, out[tag] = C.run_spec(
            name, "D3 Heatsoul " + tag,
            "pay 1000 LP -> draw 1; LP<=2000 after pay -> banish + Link<=3 Cyberse",
            deck, [BE] * 5, script, _d3_checks(lp),
            "prediction: LP 8000 draw only; LP 1500 extra summon; LP 1000 pays to 0 "
            "and loses immediately",
            classification=["resource_conversion", "lp_win_condition"],
            max_prompts=16, mzone=mz, lp=lp, opp_hand=[], opp_deck=[38339996] * 40)
    return {k: v["engine_verification"] for k, v in out.items()}


def _d4_checks(res, rec):
    ev = res.get("events") or ()
    mz = rec["final_state"]["zones"]["0"]["mzone"]
    lap = next((e for e in mz if e["code"] == 88021907), {})
    overlays = [o if isinstance(o, int) else o.get("code")
                for o in (lap.get("overlays") or [])]
    return {
        "trap_activated_opp_turn": any(e.get("kind") == "chain_activate" and
                                       e.get("code") == 87804365 for e in ev),
        "lapis_summoned": any(e.get("kind") == "spsummoned" for e in ev),
        "overlays": overlays == [17946349, 16360142],
        "opp_hand_minus_1": rec["state_delta"]["zone_count_delta"]["1"].get("hand") == -1,
        "opp_grave_38339996": 38339996 in rec["final_state"]["zones"]["1"]["grave"],
        "own_grave_2": len(rec["final_state"]["zones"]["0"]["grave"]) == 2,
    }


def run_d4():
    deck = C.make_deck([87804365, 36521307, 16360142, 17946349, 38339996],
                       extra=[88021907, 85692042])
    script = [
        {"name": "SELECT_IDLECMD", "player": 0, "prefix": "sset:c87804365"},
        {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
        {"name": "SELECT_IDLECMD", "player": 0, "prefix": "to_ep"},
        {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c87804365"},
        {"name": "SELECT_UNSELECT_CARD", "player": 0, "prefix": "unselect_pick:c16360142"},
        {"name": "SELECT_UNSELECT_CARD", "player": 0, "prefix": "unselect_pick:c17946349"},
        {"name": "SELECT_UNSELECT_CARD", "player": 0, "prefix": "unselect_pick:c36521307"},
        {"name": "SELECT_CARD", "player": 0, "prefix": "select:c88021907"},
        {"name": "SELECT_EFFECTYN", "player": 0, "prefix": "yes:c88021907"},
        {"name": "SELECT_CARD", "player": 0, "prefix": "select:c36521307@p0:132"},
        {"name": "SELECT_OPTION", "player": 0, "prefix": "option:"},
    ]
    _, rec = C.run_spec(
        "d4_super_factorial", "D4 超阶乘 full sequence",
        "set -> opp turn -> activate -> Xyz 拉普拉斯 -> detach -> mill",
        deck, [87804365] + [VAN] * 4, script, _d4_checks,
        "prediction: 3 GY materials -> 拉普拉斯 overlays [17946349,16360142], "
        "one opponent hand card 38339996 milled",
        classification=["state_delta_observed", "resource_conversion",
                        "opponent_turn_interaction"],
        max_prompts=34, grave=[36521307, 17946349, 16360142],
        opp_mzone=[{"code": BE, "position": 1, "sequence": 0}],
        opp_hand=[38339996] * 5, opp_deck=[38339996] * 40)
    return rec["engine_verification"]


def run_all():
    return {"d3": run_d3(), "d4": run_d4()}
