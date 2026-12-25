"""Future-interference interface: scenarios over virtual and real hands."""
import time

from experiments.circular_v2.r23 import identity as ID

from . import model as MD
from . import paths
from .interference_ops import analyze_state, negate_step
from . import virtual_cards as VC
from . import virtual_scenarios as VS

GENERIC_SCENARIOS = (
    "none", "negate_first_activation", "negate_first_monster_effect",
    "banish_grave_card", "nibiru_tribute_field", "negate_second_action",
)
TEST_CARD_MAP = {
    "ash_blossom_14558127": {"generic_scenario": "negate_first_activation",
                             "kind": "negate activation from hand"},
    "impermanence_10045474": {"generic_scenario":
                              "negate_first_monster_effect",
                              "kind": "negate field monster effects"},
    "effect_veiler_97268402": {"generic_scenario":
                               "negate_first_monster_effect",
                               "kind": "negate field monster effects"},
    "dd_crow_23434538": {"generic_scenario": "banish_grave_card",
                         "kind": "banish a grave card"},
    "nibiru_27267625": {"generic_scenario": "nibiru_tribute_field",
                        "kind": "tribute all field monsters"},
    "maxx_c": {"generic_scenario": None,
               "kind": "resource-adding (draw); abstract draw only counts"},
}


def _deck_for_hand(hand):
    B = VC.CIDS["BODY"]
    T = VC.CIDS["TERM_TRAP"]
    return VC.deck(list(hand) + [T] * 6 + [B] * 8)


def run_virtual_hands():
    rows = []
    VC.register()
    try:
        for name in ("G_A_starter_4_handtraps", "G_D_starter_2ext_2ht",
                     "G_E_starter_2aux_2ht", "G9_backup_starter",
                     "G10_aux_protect_starter"):
            spec = VS.USER_HAND_SPECS[name]
            deck = _deck_for_hand(spec["hand"])
            opts = {"opp_field": [VC.CIDS["BODY"]]} if spec["opp_window"] \
                else None
            st = MD.build_state(deck, spec["hand"], opts)
            rows.append({"hand": name, **analyze_state(st)})
    finally:
        VC.cleanup()
    return rows


def run_real_hands():
    from experiments.circular_v2.r231 import decks as DK
    out = []
    for deck_name in ("zhanji", "yaosheng", "hero"):
        deck = DK.load_deck(deck_name)
        for hi, hand in enumerate((deck["main"][:5], deck["main"][5:10],
                                   deck["main"][10:15])):
            try:
                st = MD.build_state(deck, hand)
                a = analyze_state(st, depth=3, budget=100)
                out.append({"deck": deck_name, "hand_index": hi,
                            "hand": hand,
                            "hand_names": [ID.name(c) for c in hand], **a})
            except Exception as exc:
                out.append({"deck": deck_name, "hand_index": hi,
                            "error": repr(exc)})
    return out


def run():
    t0 = time.perf_counter()
    out = {"schema": "r24_interference_v1",
           "generic_scenarios": list(GENERIC_SCENARIOS),
           "test_card_map": TEST_CARD_MAP,
           "virtual_hands": run_virtual_hands(),
           "real_hands": run_real_hands(),
           "note": "analyzer is generic over action/resource state; test "
                   "cards are only mapped to generic scenarios at report time",
           "elapsed_s": round(time.perf_counter() - t0, 3)}
    paths.write_json(paths.OUT / "interference_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for r in d["virtual_hands"]:
        base = r["none"]
        print(r["hand"], "base eff", base["effective"], "cap",
              base["cap_count"], "field", base["field_count"],
              "term", base["terminal"], "paths", base["effective_paths"])
        for k, v in r["scenarios"].items():
            print("  ", k, "eff", v.get("effective"), "cap",
                  v.get("cap_count"), "delta", v.get("delta_cap_vs_none"),
                  "field", v.get("field_count"))
    print("real hands", len(d["real_hands"]), "elapsed", d["elapsed_s"])
