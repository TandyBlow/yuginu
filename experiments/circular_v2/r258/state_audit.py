"""Registry and CLI for the R25.8 real-engine state/event audit."""
import json

from experiments.circular_v2.r258 import state_cases_board as B
from experiments.circular_v2.r258 import state_cases_events as V
from experiments.circular_v2.r258 import state_cases_misc as M

CASES = (B.case_xyz3, B.case_detach_equip, B.case_xyz_leave, B.case_control,
         B.case_tokens, M.case_pendulum, M.case_equip, M.case_trap_monster,
         M.case_temp_banish, V.case_summon_negated,
         V.case_activation_negated, V.case_effect_negated)


def run_all():
    return [fn() for fn in CASES]


if __name__ == "__main__":
    print(json.dumps(run_all(), ensure_ascii=False, indent=1))
