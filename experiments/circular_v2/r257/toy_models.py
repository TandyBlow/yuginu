"""Small abstract rule games used to test the R25.7 definitions.

Rules of the micro game (stated once, no weights, no card names):
- A hand contains one-card "resources": N (negates an opponent combo),
  W (wall that stops one attack), D (pays 1 LP to draw 1), F (fighter; when
  played it attacks for 2 to win when the opponent has 2 LP), U = has both
  N and W, dead = nothing. The opponent acts first unless a game says so.
- Opponent models: combo (unless negated, opponent wins at once), beatdown
  (opponent's 2-ATK monster attacks us; 2 damage kills our 2 LP), burn
  (opponent deals 2 damage), passive (no opponent decisions).
- Terminal outcomes are only "win"/"lose"; no numeric rewards are assigned.
"""
from math import comb


def T(outcome):
    return {"kind": "terminal", "outcome": outcome}


def D(player, actions, obs=None):
    node = {"kind": "decision", "player": player,
            "actions": {a: ([(1.0, n)] if isinstance(n, str) else n)
                        for a, n in actions.items()}}
    if obs is not None:
        node["obs"] = obs
    return node


def C(branches):
    return {"kind": "chance",
            "actions": {"chance": [(w, n) for w, n in branches]}}


def _resp_node(hand, opp_action):
    """Our response node after the opponent's action, keyed by hand kind."""
    if opp_action == "combo":
        if hand in ("N", "U"):
            return D(0, {"negate": "our_turn", "allow": "LOSE"})
        return D(0, {"pass": "LOSE"})
    if opp_action == "attack":
        if hand in ("W", "U"):
            return D(0, {"wall": "our_turn", "pass": "LOSE"})
        return D(0, {"pass": "LOSE"})
    return "our_turn"


def _base_states(hands):
    states = {"WIN": T("win"), "LOSE": T("lose"),
              "our_turn": D(0, {"play": "WIN", "pass": "LOSE"})}
    for hand in hands:
        for act in ("combo", "attack"):
            key = "resp_%s_%s" % (act, hand)
            states[key] = _resp_node(hand, act)
    return states


def flip_game(opp_actions, hands=("N", "W", "U"),
              start_names=("s", "t", "u")):
    """Opponent acts first with `opp_actions`; starts are opponent nodes."""
    start_name = dict(zip(hands, start_names))
    states = _base_states(hands)
    for hand in hands:
        actions = {}
        for act in opp_actions:
            if act == "pass":
                actions[act] = "our_turn"
            else:
                actions[act] = "resp_%s_%s" % (act, hand)
        name = start_name[hand]
        states[name] = D(1, actions, obs={1: "opp"})
    return {"name": "flip_" + "_".join(opp_actions), "start": start_name["N"],
            "starts": start_name, "states": states}


def flip_games():
    return {"combo": flip_game(("combo",)),
            "beatdown": flip_game(("attack",)),
            "hybrid": flip_game(("attack", "combo", "pass"))}


def r2_game(opp_deck, hands=("N", "W"), start_names=("s", "t")):
    """Opponent draws one card from `opp_deck`, then chooses to act or pass.

    Opponent observation keys do not include our hidden hand; both starts
    therefore share the same opponent strategy space.
    """
    start_name = dict(zip(hands, start_names))
    states = _base_states(hands)
    for hand in hands:
        for card in ("combo", "attack"):
            sname = "opp_%s_%s" % (card, hand)
            if card == "combo":
                states[sname] = D(1, {"combo": "resp_combo_%s" % hand,
                                     "pass": "our_turn"},
                                  obs={1: ("opp", "combo")})
            else:
                states[sname] = D(1, {"attack": "resp_attack_%s" % hand,
                                      "pass": "our_turn"},
                                  obs={1: ("opp", "attack")})
    for hand in hands:
        branches = []
        for card in ("combo", "attack"):
            cnt = sum(1 for c in opp_deck if c == card)
            if cnt:
                branches.append((cnt, "opp_%s_%s" % (card, hand)))
        states[start_name[hand]] = C(branches)
    return {"name": "r2_" + "".join(c[0] for c in opp_deck),
            "start": start_name["N"], "starts": start_name,
            "states": states}


def solo_games():
    """R0 games: no opponent decisions. A = (LP2, D), B = (LP4, F)."""
    states = {"WIN": T("win"), "LOSE": T("lose"),
              "s": D(0, {"soul_draw": "s_after", "pass": "LOSE"}),
              "s_after": D(0, {"summon_attack": "WIN", "pass": "LOSE"}),
              "t": D(0, {"summon_attack": "WIN", "pass": "LOSE"}),
              "lp2_F": D(0, {"summon_attack": "WIN", "pass": "LOSE"}),
              "lp4_F": D(0, {"summon_attack": "WIN", "pass": "LOSE"})}
    return {"name": "solo_passive", "start": "s",
            "starts": {"s": "s", "t": "t", "lp2_F": "lp2_F",
                       "lp4_F": "lp4_F"}, "states": states}


def burn_game():
    """Opponent acts first: burn (2 damage) or pass; then our turn."""
    states = {"WIN": T("win"), "LOSE": T("lose"),
              "s": D(1, {"burn": "s_burn", "pass": "s_pass"},
                     obs={1: "opp"}),
              "s_burn": T("lose"),
              "s_pass": D(0, {"soul_draw": "s_after", "pass": "LOSE"}),
              "s_after": D(0, {"summon_attack": "WIN", "pass": "LOSE"}),
              "t": D(1, {"burn": "t_burn", "pass": "t_pass"},
                     obs={1: "opp"}),
              "t_burn": D(0, {"summon_attack": "WIN", "pass": "LOSE"}),
              "t_pass": D(0, {"summon_attack": "WIN", "pass": "LOSE"})}
    return {"name": "burn_opponent", "start": "s",
            "starts": {"s": "s", "t": "t"}, "states": states}


def duplicate_game(N, hand_size, nF):
    branches = []
    for k in range(0, hand_size + 1):
        w = comb(nF, k) * comb(N - nF, hand_size - k)
        if w:
            branches.append((w, "WIN" if k >= 1 else "LOSE"))
    return {"name": "dup_%d_%d_%d" % (N, hand_size, nF), "start": "start",
            "states": {"start": C(branches), "WIN": T("win"),
                       "LOSE": T("lose")}}


def synergy_game(N, hand_size, nA, nB):
    branches = []
    nD = N - nA - nB
    for a in range(0, min(nA, hand_size) + 1):
        for b in range(0, min(nB, hand_size - a) + 1):
            d = hand_size - a - b
            if d > nD:
                continue
            w = comb(nA, a) * comb(nB, b) * comb(nD, d)
            if w:
                branches.append((w, "WIN" if a >= 1 and b >= 1 else "LOSE"))
    return {"name": "syn_%d_%d_%d_%d" % (N, hand_size, nA, nB),
            "start": "start",
            "states": {"start": C(branches), "WIN": T("win"),
                       "LOSE": T("lose")}}


def loop_games():
    noop = {"name": "noop_loop", "start": "A",
            "states": {"A": D(0, {"tick": "A", "stop": "LOSE"}),
                       "LOSE": T("lose")}}
    gain = {"name": "gain_loop", "start": "G0",
            "states": {"G0": D(0, {"gain": "G1", "pass": "LOSE"}),
                       "G1": D(0, {"gain": "G2", "win": "WIN"}),
                       "G2": D(0, {"win": "WIN", "pass": "LOSE"}),
                       "WIN": T("win"), "LOSE": T("lose")}}
    return {"noop": noop, "gain": gain}
