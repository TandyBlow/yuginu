"""Run a planner schedule in the real ocgcore engine."""
from ..r12.verify_engine import Driver
from .engine_policy import PlanPolicy
from .engine_spec import spec_from_plan


def run_plan(plan, seed=7, generic_opp_monster=None, generic_our_monster=None,
             opp_hand=None, max_prompts=180, extra_spec=None,
             opp_mode="pass", opp_choice_index=0):
    spec = spec_from_plan(plan, seed=seed,
                          generic_opp_monster=generic_opp_monster,
                          generic_our_monster=generic_our_monster,
                          opp_hand=opp_hand, extra=extra_spec)
    d = Driver(spec)
    pol = PlanPolicy(d, plan, opp_mode=opp_mode,
                     opp_choice_index=opp_choice_index)
    rec = d.run(pol.choose, pol.should_stop, max_prompts=max_prompts)
    keys = ("kind", "code", "controller", "info", "from", "to", "player",
            "value", "reason")
    rec["events_full"] = [{k: e[k] for k in keys if k in e}
                          for e in d.session.events]
    d.close()
    rec["policy"] = {"used_steps": sorted(pol.used),
                     "target_chosen": pol.target_chosen,
                     "target_i": pol.target_i,
                     "offered": pol.offered,
                     "failures": pol.failures,
                     "final_our_turn": pol.our_turn()}
    rec["spec"] = spec
    return rec
