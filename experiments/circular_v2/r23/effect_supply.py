"""Normalize R12 op/capability atoms into R23 supply records."""
from .effect_supply_ctx import _Builder
from .effect_supply_match import (_alt_group, _dedupe_ops, _exists_for,
                                  _filter_key)
from .effect_supply_ops import _emit_op
from .effect_supply_post import (_apply_passive, _emit_caps,
                                 _interaction_fallback,
                                 _post_process_supplies)
from .effect_supply_scope import (ACTION_KINDS, _INTERACTION_CAPS,
                                  _LOCK_CAPS, _NAME_MAP, _UTILITY_CAPS,
                                  _code_by_name, _empty_filter,
                                  _merge_missing, _parse_scope,
                                  _text_fallback)


def build_supplies(ident, eff, meta, cid, v2_procs=None):
    desc = ident.get("desc") or ""
    kind = eff.get("kind") or ""
    b = _Builder(meta)
    provisions = eff.get("provisions") or []
    ops = _dedupe_ops([p for p in provisions if p.get("kind") == "op"])
    caps = [p for p in provisions if p.get("kind") == "capability"]
    alt = _alt_group(ident, eff, ops)
    for o in ops:
        _emit_op(b, o, eff, desc, alt)
    b.supplies = _post_process_supplies(b.supplies, eff, desc, cid)
    _interaction_fallback(b, desc, kind)
    passive = kind in ("field", "continuous", "single")
    cap_names = _emit_caps(b, caps, kind, meta, eff, passive)
    _apply_passive(b.supplies, kind, passive)
    return {"supplies": b.supplies, "used_exists": b.used,
            "unmodeled": b.unmodeled, "caps": cap_names, "alt": alt}
