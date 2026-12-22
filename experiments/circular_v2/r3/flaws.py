"""Counterexample probes: visible CA vs future plays, interrupts, LP, battle."""
from .scripted import base_spec, run_scripted, choose_by_prefix
from .test_cards import (
    POT_OF_GREED, NUMBER_38, HERO_BURSTINATRIX, MST,
)
from ..card_data import FILLERS, HEAT, CIRC, RIBO, LAP
from ..scenarios import make_scenario
from .search_r3 import run_search
from .interference_base import Script, run_target


def five_dead_vs_interrupt(with_interrupt):
    fillers = [{"code": FILLERS[i], "position": 1, "sequence": i} for i in range(5)]
    if with_interrupt:
        mzone = [{"code": NUMBER_38, "position": 1, "sequence": 0}] + [
            {"code": FILLERS[i], "position": 1, "sequence": i} for i in range(1, 5)]
    else:
        mzone = fillers
    spec = base_spec(mzone=mzone, opp_hand=[POT_OF_GREED],
                     opp_deck=FILLERS * 3, turn_limit=2)
    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 1:
            for c in raw:
                if c["label"].startswith("activate:c55144522"):
                    st["acted"] = True
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_PLACE":
            return choose_by_prefix(raw, ["place:"])
        if name == "SELECT_CHAIN":
            if pl == 0 and with_interrupt:
                for c in raw:
                    if "c63767246" in c["label"]:
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        if name == "SELECT_CARD":
            return choose_by_prefix(raw, ["select:"])
        return choose_by_prefix(raw, ["to_ep", "no_chain", "place:", "select:", "position:1"])
    return run_target(spec, Script(h))


def _battle_win():
    blue_eyes = 89631139
    spec = base_spec(
        mzone=[{"code": blue_eyes, "position": 1, "sequence": i} for i in range(3)],
        turn_limit=3, opp_lp=8000, allow_battle=True)
    log = []

    def h(p, raw, s, i, snap):
        name, pl = p["name"], p.get("player")
        log.append((i, name, pl, snap["lp"][1]))
        if name == "SELECT_IDLECMD" and pl == 0:
            for c in raw:
                if c["label"] == "to_bp":
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_BATTLECMD":
            for c in raw:
                if c["label"].startswith("attack:"):
                    return c
            return choose_by_prefix(raw, ["to_m2", "to_ep"])
        return choose_by_prefix(raw, ["to_bp", "attack:", "to_m2", "to_ep",
                                      "no_chain", "yes:", "select:"])
    res = run_scripted(
        spec, h, mode="lua", max_steps=80,
        stop_fn=lambda rec, s, snap: snap["lp"][1] <= 0)
    return {
        "initial_ca": res["initial_ca"]["value"],
        "opp_lp_initial": 8000,
        "opp_lp_final": res["final_snapshot"]["lp"][1],
        "damage": 8000 - res["final_snapshot"]["lp"][1],
        "attack_prompts": sum(1 for x in log if x[1] == "SELECT_BATTLECMD"),
        "steps": len(res["steps"]),
    }


def _bricks():
    spec = base_spec(hand=FILLERS[:5], turn_limit=1)
    res = run_scripted(spec, lambda p, raw, s, i, snap: choose_by_prefix(
        raw, ["to_ep", "no_chain", "yes:", "select:"]),
        mode="lua", max_steps=10)
    return {
        "initial_ca": res["initial_ca"]["value"],
        "final_ca": res["final_ca"]["value"],
        "opp_lp_final": res["final_snapshot"]["lp"][1],
        "steps": len(res["steps"]),
    }


def _heatsoul(lp=3500):
    spec = base_spec(mzone=[{"code": HEAT, "position": 1, "sequence": 0}],
                     lp=lp, deck=FILLERS * 3, extra=[RIBO], turn_limit=1)
    def h(p, raw, s, i, snap):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 0:
            for c in raw:
                if c["label"].startswith("activate:c61245672"):
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_YESNO":
            return choose_by_prefix(raw, ["no:"])
        return choose_by_prefix(raw, ["no_chain", "yes:", "no:", "select:", "to_ep"])
    res = run_scripted(spec, h, mode="lua", max_steps=20)
    return {
        "initial_ca": res["initial_ca"]["value"],
        "final_ca": res["final_ca"]["value"],
        "lp_initial": lp,
        "lp_final": res["final_snapshot"]["lp"][0],
        "steps": len(res["steps"]),
    }


def _bricks_vs_circular():
    out = {}
    for label, spec in (
        ("bricks", make_scenario(name="bricks", remove=CIRC)),
        ("circular", make_scenario(name="circular")),
    ):
        res = run_search(spec, budget=150, timeout=60.0, order="default")
        s = res["summary"]
        out[label] = {
            "initial_ca": s["initial_ca"]["value"] if s.get("initial_ca") else None,
            "nodes": s["stats"]["nodes_explored"],
            "boards": s["distinct_boards"],
            "terminals": s["terminal_count"],
            "stable_peak": s["ca_hook"]["stable_peak"],
            "terminal_value_max": s["terminal_value_max"],
            "top_terminations": s["stats"]["terminations"],
        }
    return out


def _laplacian_send():
    spec = base_spec(
        extra=[LAP],
        mzone=[{"code": HERO_BURSTINATRIX, "position": 1, "sequence": i}
               for i in range(3)],
        opp_hand=FILLERS[:2],
        opp_mzone=[{"code": FILLERS[2], "position": 1, "sequence": 0}],
        opp_szone=[{"code": MST, "position": 0x0A, "sequence": 0}],
        turn_limit=1)
    st = {"options": 0, "overlay_done": False}

    def h(p, raw, s, i, snap):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 0:
            for c in raw:
                if c["label"].startswith("spsummon:c88021907"):
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_CARD":
            if (not st["overlay_done"] and raw
                    and raw[0]["label"].startswith("select:c98266377@p0:132")):
                st["overlay_done"] = True
                return raw[-1]
            return choose_by_prefix(raw, ["select:"])
        if name == "SELECT_OPTION":
            st["options"] += 1
            return raw[min(st["options"] - 1, len(raw) - 1)] if raw else None
        if name == "SELECT_CHAIN":
            if pl == 0:
                for c in raw:
                    if "c88021907" in c["label"]:
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        return choose_by_prefix(raw, ["select:", "place:0/4/", "position:1",
                                      "no_chain", "to_ep", "yes:"])
    res = run_scripted(spec, h, mode="lua", max_steps=40)
    return {
        "initial_ca": res["initial_ca"],
        "final_ca": res["final_ca"],
        "delta": res["final_ca"]["value"] - res["initial_ca"]["value"],
        "opponent_hand_lost": res["initial_ca"]["opp_hand"] - res["final_ca"]["opp_hand"],
        "opponent_field_lost": res["initial_ca"]["opp_field"] - res["final_ca"]["opp_field"],
        "self_field_lost": res["initial_ca"]["self_field"] - res["final_ca"]["self_field"],
        "steps": len(res["steps"]),
    }


def run_flaws():
    return {
        "laplacian_send": _laplacian_send(),
        "five_dead_vs_interrupt": {
            "dead": five_dead_vs_interrupt(False),
            "interrupt": five_dead_vs_interrupt(True),
        },
        "battle_win_low_ca": _battle_win(),
        "bricks_hand": _bricks(),
        "bricks_vs_circular": _bricks_vs_circular(),
        "heatsoul_lp_draw": _heatsoul(3500),
        "heatsoul_lp_low": _heatsoul(1500),
        "restriction_irrelevant": {
            "card": "Mathmech Sigma (27182739)",
            "engine_condition": "c27182739.splimit: not RACE_CYBERSE and LOCATION_EXTRA",
            "nine_card_extra": "all Cyberse (DAL/SPLASH/HEAT/RIBO/LAP)",
            "consequence": "zero blocked actions in this extra deck; C(s) excludes restrictions",
        },
    }
