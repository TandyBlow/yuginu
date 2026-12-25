"""Twenty virtual mathematical cases A-T for the R25 constraint model."""


def a(id_, **kw):
    d = {"id": id_, "uses": 1, "impedance": True}
    d.update(kw)
    return d


def _events_n(n=1, key="monster_effect"):
    return {key: n}


def scenarios():
    omni = lambda i, ev="any": a(i, kind="negate", event_options=[ev],
                                 hardness="hard", negate_scope="omni")
    out = {}
    out["A"] = {"actions": [omni("n1"), omni("n2"), omni("n3")],
                "events": {"monster_effect": 3}}
    out["B"] = {"actions": [
        omni("omni", "monster_effect"),
        a("mneg", kind="negate", event_options=["monster_effect"],
          hardness="hard", negate_scope="monster"),
        a("sneg", kind="negate", event_options=["spell_activation",
                                                  "trap_activation"],
          hardness="hard", negate_scope="spell_trap")],
        "events": {"monster_effect": 2, "spell_activation": 1,
                   "trap_activation": 1}}
    out["C"] = {"actions": [
        omni("omni"),
        a("send", kind="removal", removal_subtype="send_grave",
          targets={"opponent_monster": 1}),
        a("destroy2", kind="removal", removal_subtype="destroy",
          targets={"opponent_monster": 1},
          extra={"target_cards": 2})],
        "events": {"monster_effect": 1},
        "targets": {"opponent_monster": 2}}
    out["D"] = {"actions": [
        omni("omni"),
        a("wipe", kind="removal", removal_subtype="destroy",
          targets={"opponent_monster": 1}, targets_all=True,
          target_scope="all", target_count="all"),
        a("gybanish", kind="grave_banish", targets={"opponent_grave": 1})],
        "events": {"monster_effect": 1},
        "targets": {"opponent_monster": 2, "opponent_grave": 2}}
    out["E"] = {"actions": [
        omni("omni"),
        a("discard1", kind="discard", impedance=False,
          targets={"opponent_hand": 1}),
        a("gylock", kind="lock", impedance=False, continuous=True)],
        "events": {"monster_effect": 1},
        "targets": {"opponent_hand": 1}}
    out["F"] = {"actions": [
        a(n, kind="negate", costs={"material": 1}) for n in ("f1", "f2", "f3")],
        "initial_resources": {"material": 2}}
    out["G"] = {"actions": [
        a(n, kind="negate", group="activation_window", group_limit=1)
        for n in ("g1", "g2", "g3")]}
    out["H"] = {"actions": [
        a("all_in_one", kind="negate", hardness="hard",
          event_options=["monster_effect"], attached_processing=["destroy",
          "discard"], discard_cards=1, targets={"opponent_hand": 1})],
        "events": {"monster_effect": 1}, "targets": {"opponent_hand": 1}}
    out["I"] = {"actions": [
        a("modes", kind="removal", modes=["remove_monster", "remove_spell",
                                          "negate"], targets={"opponent_monster": 1})],
        "targets": {"opponent_monster": 1}}
    out["J"] = {"actions": [
        a("wipe", kind="removal", must_be_first=True,
          destroys=["neg1", "neg2"], targets={"opponent_monster": 1},
          targets_all=True, target_scope="all", target_count="all"),
        a("neg1", kind="negate", event_options=["monster_effect"]),
        a("neg2", kind="negate", event_options=["monster_effect"])],
        "events": {"monster_effect": 2}, "targets": {"opponent_monster": 1}}
    out["K"] = {"actions": [
        a("protect", kind="protection", impedance=False,
          protection_scope="target", continuous=True)]}
    out["L"] = {"actions": [
        a("gylock", kind="lock", impedance=False, continuous=True,
          lock_scope="grave_effect")]}
    out["M"] = {"actions": [
        a("discard5", kind="discard", impedance=False,
          targets={"opponent_hand": 5}, targets_all=True)],
        "targets": {"opponent_hand": 5}, "meta": {"win": False}}
    out["N"] = {"actions": [
        a("win", kind="direct_win", impedance=False)],
        "meta": {"win": True}}
    out["O"] = {"actions": [
        a("ht1", kind="negate", event_options=["monster_effect"]),
        a("ht2", kind="negate", event_options=["spell_activation"]),
        a("ht3", kind="negate", event_options=["trap_activation"])],
        "events": {}}
    out["P"] = {"actions": [
        a("repeat", kind="negate", uses=None, costs={"resource": 1})],
        "initial_resources": {"resource": 3}}
    out["Q"] = {"actions": [
        a("producer", kind="resource", impedance=False, grants={"material": 1}),
        a("consumer", kind="negate", costs={"material": 1},
          event_options=["monster_effect"])],
        "events": {"monster_effect": 1},
        "counterfactuals": {"no_producer": {"actions": [
            a("consumer", kind="negate", costs={"material": 1},
              event_options=["monster_effect"])],
            "events": {"monster_effect": 1}}}}
    out["R"] = {"terminals": {
        "R1": {"impedance": 1, "negate": 1, "removal": 0, "erase": 0,
               "grave_banish": 0, "discard": 0, "locks": 0,
               "protections": 1, "recovery": 0, "direct_wins": 0},
        "R2": {"impedance": 1, "negate": 1, "removal": 0, "erase": 0,
               "grave_banish": 0, "discard": 0, "locks": 0,
               "protections": 0, "recovery": 1, "direct_wins": 0}}}
    out["S"] = {"contexts": {
        "offense": {"actions": [a("s_eff", kind="removal",
                                  event_options=["monster_effect"],
                                  targets={"opponent_monster": 1})],
                    "events": {"monster_effect": 1},
                    "targets": {"opponent_monster": 1}},
        "defense": {"actions": [a("s_eff", kind="protection",
                                  impedance=False,
                                  event_options=["opponent_targets_own"])],
                    "events": {"opponent_targets_own": 1}}}}
    out["T"] = {"actions": [
        a("force", kind="resource", impedance=False,
          provides_events=["forced_activation"]),
        a("negate", kind="negate", event_options=["forced_activation"])],
        "events": {},
        "counterfactuals": {
            "no_force": {"actions": [
                a("negate", kind="negate",
                  event_options=["forced_activation"])],
                "events": {}}}}
    out["_expected"] = {
        "A": [3, 3, 3, 3, 3, 3], "B": [3, 3, 3, 3, 3, 3],
        "C": [3, 3, 3, 3, 3, 3], "D": [3, 3, 3, 3, 3, 3],
        "E": [1, 1, 1, 1, 1, 1], "F": [3, 3, 2, 2, 2, 2],
        "G": [3, 3, 1, 1, 1, 1], "H": [1, 1, 1, 1, 1, 1],
        "I": [1, 1, 1, 1, 1, 1], "J": [3, 3, 3, 1, 1, 1],
        "K": [0, 0, 0, 0, 0, 0], "L": [0, 0, 0, 0, 0, 0],
        "M": [0, 0, 0, 0, 0, 0], "N": [0, 0, 0, 0, 0, 0],
        "O": [3, 3, 3, 3, 0, 0], "P": [1, 3, 3, 3, 3, 3],
        "Q": [1, 1, 1, 1, 1, 1], "T": [1, 1, 1, 1, 1, 1],
    }
    return out
