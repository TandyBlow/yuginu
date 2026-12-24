"""Apply one hyperedge/tactic to a planner state with resource conservation."""
from .plan_reqs import _match_generic, _sel_ok, _selection_variants, _ss_conflict
from .plan_req_match import match_requirements
from .plan_outputs import finish_variants


def apply_edge(edge, state, max_branches=8):
    reqs = list(edge.get("inputs_detail") or []) +         list(edge.get("consumes_detail") or [])
    variants = match_requirements(reqs, state,
                                  edge.get("outputs_detail"), max_branches)
    if not variants:
        return []
    return finish_variants(edge, variants)
