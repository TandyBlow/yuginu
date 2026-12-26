"""P4 relaxation orchestrator."""
from experiments.circular_v2.r2512.threshold_relax_a import (
    relaxation_normal, relaxation_overlap, relaxation_two_starter,
    relaxation_unequal)
from experiments.circular_v2.r2512.threshold_relax_b import (
    relaxation_capacity, relaxation_rebuild, relaxation_search_drawn,
    relaxation_stay)


def run_relaxations():
    cases = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 2), (2, 4), (5, 6),
             (6, 5)]
    funcs = [("R1_unequal_entries", relaxation_unequal),
             ("R2_normal_competition", relaxation_normal),
             ("R3_overlap_interference_starter", relaxation_overlap),
             ("R4_two_starter_same_name", relaxation_two_starter),
             ("R5_search_target_drawn", relaxation_search_drawn),
             ("R6_stay_host", relaxation_stay),
             ("R7_extra_capacity_low", relaxation_capacity),
             ("R8_rebuild_after_disrupt", relaxation_rebuild)]
    out = {}
    for name, fn in funcs:
        out[name] = [fn(n, h) for n, h in cases]
    return out
