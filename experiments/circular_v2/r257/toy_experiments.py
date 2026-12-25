"""Computed experiments over the toy rule games (no hand-tuned weights)."""
from . import equivalence as EQ, regimes as RG, toy_models as TM


def _prof(game, s):
    return [round(v, 6) for v in RG.profile(game, s)]


def _cmp_obj(game, s, t):
    c = RG.compare(game, s, t)
    return {"s_dominates_t": c["s_dominates_t"]["dominates"],
            "s_strict": c["s_dominates_t"]["strict"],
            "t_dominates_s": c["t_dominates_s"]["dominates"],
            "incomparable": c["incomparable"],
            "profile_s": [round(v, 6) for v in c["profile_s"]],
            "profile_t": [round(v, 6) for v in c["profile_t"]]}


def exp_regime_flip():
    games = TM.flip_games()
    out = {}
    for name, g in games.items():
        out[name] = {"s": _prof(g, "s"), "t": _prof(g, "t"), "u": _prof(g, "u"),
                     "compare_s_t": _cmp_obj(g, "s", "t"),
                     "compare_u_s": _cmp_obj(g, "u", "s")}
    out["model_flip"] = {
        "combo_s_gt_t": RG.profile(games["combo"], "s") == [1.0] and
                        RG.profile(games["combo"], "t") == [0.0],
        "beatdown_t_gt_s": RG.profile(games["beatdown"], "t") == [1.0] and
                           RG.profile(games["beatdown"], "s") == [0.0],
        "hybrid_incomparable": _cmp_obj(games["hybrid"], "s", "t")["incomparable"],
        "hybrid_interval_s": RG.interval(games["hybrid"], "s"),
        "hybrid_interval_t": RG.interval(games["hybrid"], "t"),
    }
    return out


def exp_r2_fixed_deck():
    out = {}
    for deck, tag in ((( "combo", "combo", "attack"), "combo_heavy"),
                      (("combo", "attack", "attack"), "attack_heavy")):
        g = TM.r2_game(deck)
        c = _cmp_obj(g, "s", "t")
        out[tag] = {"deck": list(deck), "compare_s_t": c,
                    "interval_s": RG.interval(g, "s"),
                    "interval_t": RG.interval(g, "t"),
                    "maximin_s": RG.minimax(g, "s"),
                    "maximin_t": RG.minimax(g, "t")}
    out["flip_between_decks"] = (out["combo_heavy"]["maximin_s"] >
                                  out["combo_heavy"]["maximin_t"] and
                                  out["attack_heavy"]["maximin_s"] <
                                  out["attack_heavy"]["maximin_t"])
    return out


def exp_lp_card():
    solo = TM.solo_games()
    burn = TM.burn_game()
    return {
        "solo_passive": {s: RG.solo(solo, solo["starts"][s])
                         for s in ("s", "t", "lp2_F", "lp4_F")},
        "burn_opponent": {
            "compare_s_t": _cmp_obj(burn, "s", "t"),
            "interval_s": RG.interval(burn, "s"),
            "interval_t": RG.interval(burn, "t"),
        },
    }


def exp_duplicates():
    rows = []
    for n in range(0, 4):
        p = RG.solo(TM.duplicate_game(5, 2, n), "start")["win_prob"]
        rows.append({"copies": n, "win_prob": round(p, 6)})
    for i in range(1, len(rows)):
        rows[i]["marginal"] = round(rows[i]["win_prob"] -
                                    rows[i - 1]["win_prob"], 6)
    syn = []
    for nB in (1, 2, 3):
        p1 = RG.solo(TM.synergy_game(6, 2, 1, nB), "start")["win_prob"]
        p2 = RG.solo(TM.synergy_game(6, 2, 2, nB), "start")["win_prob"]
        syn.append({"nA": 1, "nB": nB, "win_prob": round(p1, 6),
                    "marginal_add_A": round(p2 - p1, 6)})
    return {"single_starter_N5_h2": rows, "synergy_N6_h2": syn,
            "synergy_marginal_grows_with_nB":
                syn[0]["marginal_add_A"] < syn[-1]["marginal_add_A"]}


def game_lts(game):
    """Convert a toy game (player 0 / chance / terminals) to an LTS."""
    states, trans, term = [], {}, {}
    for sid, v in game["states"].items():
        states.append(sid)
        if v["kind"] == "terminal":
            term[sid] = v.get("outcome")
            trans[sid] = []
        elif v["kind"] == "chance":
            term[sid] = None
            trans[sid] = [("chance_%d" % i, "chance", n)
                          for i, (_, n) in enumerate(v["actions"]["chance"])]
        else:
            term[sid] = None
            for act, ch in v["actions"].items():
                for _, n in ch:
                    trans.setdefault(sid, []).append((act, None, n))
    return states, trans, term


def exp_loops_and_equiv():
    lp = TM.loop_games()
    noop = RG.solo(lp["noop"], "A")
    gain0 = RG.solo(lp["gain"], "G0")
    gain1 = RG.solo(lp["gain"], "G1")
    st, tr, te = game_lts(lp["gain"])
    part = EQ.partition_refinement(st, tr, te)
    stn, trn, ten = game_lts(lp["noop"])
    partn = EQ.partition_refinement(stn, trn, ten)
    return {
        "noop": noop, "gain0": gain0, "gain1": gain1,
        "gain_G0_vs_G1_bisimilar": part["G0"] == part["G1"],
        "noop_A_vs_LOSE_bisimilar": partn["A"] == partn["LOSE"],
        "note": "productive repeat G0->G1 is not merged; no-op self-loop has no win",
    }


def exp_hidden_info():
    # Two hidden states share one observation key; one action wins in each.
    states = {
        "start": TM.C([(1, "h1"), (1, "h2")]),
        "WIN": TM.T("win"), "LOSE": TM.T("lose"),
        "h1": TM.D(0, {"A": "WIN", "B": "LOSE"}, obs={0: "same"}),
        "h2": TM.D(0, {"A": "LOSE", "B": "WIN"}, obs={0: "same"}),
    }
    game = {"name": "hidden_deck_order", "start": "start", "states": states}
    observed_best = max(
        sum(1.0 for h in ("h1", "h2")
            if states[h]["actions"][a][0][1] == "WIN") / 2
        for a in ("A", "B"))
    prophet = RG.solo(game, "start")["win_prob"]
    return {"observed_best": round(observed_best, 6),
            "prophet_best": round(prophet, 6),
            "obs_key_shared": states["h1"]["obs"] == states["h2"]["obs"],
            "prophet_exploits_hidden": prophet > observed_best}


def run_all():
    return {"regime_flip": exp_regime_flip(), "r2_fixed_deck": exp_r2_fixed_deck(),
            "lp_card": exp_lp_card(), "duplicates": exp_duplicates(),
            "loops_equiv": exp_loops_and_equiv(),
            "hidden_info": exp_hidden_info()}
