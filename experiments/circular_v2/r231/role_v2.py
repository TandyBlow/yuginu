"""R23.1 role classification facade (compatibility re-exports)."""
from .role_analyze import analyze_card
from .role_context import (ROLE_ORDER, _best, _cap_items, _hopt_conflict,
                           _remove_card, _trace_expands, _uses_card,
                           run_context)
from .role_partners import _auto_partners, _has_search_target
from .role_virtual import (_hand_supply_partner, _simple_mzone_filter,
                           _virtual_body_from_filter)

__all__ = [
    "ROLE_ORDER", "_remove_card", "_uses_card", "_cap_items", "_best",
    "_trace_expands", "run_context", "_hopt_conflict", "_auto_partners",
    "_virtual_body_from_filter", "_hand_supply_partner",
    "_simple_mzone_filter", "analyze_card", "_has_search_target",
]
