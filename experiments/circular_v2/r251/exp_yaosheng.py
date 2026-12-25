"""Yaosheng + cross-axis experiment summary."""
import time

from . import cards as C
from . import exp_zhanji as EZ
from . import forward as FW
from . import materials as MT
from . import paths as P
from . import procedures as PR
from . import status as ST


def _deck_ids(deck):
    return sorted(set(deck["main"] + deck["extra"]))


def run(do_search=True):
    t0 = time.time()
    deck = P.read_ydk(P.R25_OUT / "decks" / "yaosheng_r25_40_15.ydk")
    ids = _deck_ids(deck)
    auto = EZ._auto_summary(deck)
    out = {"schema": "r251_yaosheng_v1",
           "auto": {k: v for k, v in auto.items()
                    if k in ("cards", "actions", "cards_with_actions",
                             "cap_counts", "unmodeled_cards")},
           "extra_crystal_wing": {
               "in_extra": 50954680 in deck["extra"],
               "procedure": {k: v for k, v in
                             PR.procedure(50954680).items()
                             if k in ("kind", "method", "non_tuner_min",
                                      "filter", "non_tuner_filter")},
               "material_test_tuner1_plus_synchro7": MT.check(
                   50954680, [{"cid": 9742784}, {"cid": 16926971}],
                   limit=2)["legal"],
           },
           "name_question_chongguang_vs_hongguang": {
               "41420027_in_deck": 41420027 in ids,
               "79606837_in_extra": 79606837 in deck["extra"],
               "79606837_name": C.name(79606837),
               "41420027_name": C.name(41420027),
           }}
    setcodes = {}
    for cid in ids:
        try:
            sc = C.setcodes(cid)
        except Exception:
            sc = []
        for s in sc:
            setcodes.setdefault(str(s), []).append(cid)
    out["setcode_groups"] = {k: {"count": len(v),
                                 "sample": [C.name(x) for x in v[:6]]}
                             for k, v in setcodes.items()
                             if len(v) >= 2}
    if do_search:
        hands = {
            "huashi_single": [13597785, 14558127, 23434538, 59438930,
                              42141493],
            "joint_lower": [10266279, 13597785, 56651978, 25661743,
                            23434538],
        }
        out["forward"] = {}
        for name, hand in hands.items():
            res = FW.search(deck, hand, budget_nodes=50, max_depth=8)
            b = res["best"]
            out["forward"][name] = {
                "hand": hand,
                "states_explored": res["states_explored"],
                "frontier_remaining": res["frontier_remaining"],
                "budget_exhausted": res["budget_exhausted"],
                "best_profile": {k: v for k, v in
                                 (b or {}).get("profile", {}).items() if v},
                "best_steps": (b or {}).get("steps"),
                "status": ST.status_from_search(res, goal=None, mode="M3"),
            }
    out["crystal_wing_why_not_discovered"] = (
        "procedure and material solver parse Crystal Wing (tuner + Synchro "
        "non-tuner Lv8); engine differential verified it; 50-node forward "
        "search from the single lower-monster hand did not assemble the "
        "2-step tuner/synchro board before budget exhaustion (budget-exhausted, "
        "not proven unreachable)")
    out["elapsed_s"] = round(time.time() - t0, 2)
    return out
