"""Match a single plan operation against legal choices."""
from .plan_model import CARD_PREFIXES
from .plan_match_helpers import (_choice_cards, _loc_ok, _op_refs,
                                  _protected_codes, _role_eligible,
                                  _same_code_multiset)


def match_op(op, prompt, views, tier, pending_ops=None):
    """Return list of (view_index, quality, penalty) matching one plan op."""
    out = []
    pname = op.get("prompt")
    if pname != prompt:
        return out
    typ = op.get("type")
    refs = _op_refs(op)
    op_codes = [int(r["code"]) for r in refs if r.get("code")]
    op_locs = sorted({int(r["location"]) for r in refs
                      if r.get("location") is not None})
    protected = _protected_codes(pending_ops or [], op["op_id"])
    for vi, view in enumerate(views):
        label = view.get("label", "")
        parsed, cards = _choice_cards(view)
        v_codes = [c["code"] for c in cards]
        v_prefix = parsed.get("prefix")
        quality = None
        if tier == "T0":
            if label == op.get("label"):
                quality = 0
        elif typ in ("no_chain", "finish", "to_ep", "to_bp", "to_m2",
                     "cancel", "select:none"):
            if label == op.get("label"):
                quality = 0
        elif typ in CARD_PREFIXES:
            if v_prefix == typ and _same_code_multiset(
                    [{"code": c} for c in op_codes],
                    [{"code": c} for c in v_codes]):
                loc_ok = all(_loc_ok(r.get("location"), c.get("loc"))
                             for r, c in zip(refs, cards)) if refs else True
                eff_ok = (not op.get("desc") or parsed.get("desc") ==
                          op.get("desc") or typ != "chain")
                if loc_ok and eff_ok:
                    quality = 1
        elif typ == "chain":
            if v_prefix == "chain" and v_codes == op_codes[:1]:
                if not op.get("desc") or parsed.get("desc") == op["desc"]:
                    quality = 1
        elif typ in ("select", "select_sum", "unselect_pick", "unselect"):
            v_locs = sorted({int(c["loc"]) for c in cards
                             if c.get("loc") is not None})
            loc_match = (not op_locs or op_locs == v_locs)
            if v_prefix in ("select", "select_sum", "unselect_pick",
                            "unselect") and loc_match and _same_code_multiset(
                    [{"code": c} for c in op_codes],
                    [{"code": c} for c in v_codes]):
                quality = 1
            elif (typ in ("select", "select_sum", "unselect_pick")
                  and tier in ("T1", "T2", "T3")):
                all_hand = bool(cards) and all(
                    c.get("loc") == 2 for c in cards)
                op_hand = bool(refs) and all(
                    r.get("location") == 2 for r in refs)
                if all_hand and op_hand and len(cards) == len(refs):
                    quality = 3
                elif tier in ("T2", "T3") and cards and len(cards) == len(refs):
                    role = _role_eligible(op) if refs else None
                    if role is None and refs and any(
                            (r.get("role") or {}).get("any") for r in refs):
                        if loc_match or not op_locs:
                            quality = 2
                    elif role and all(c["code"] in role for c in cards):
                        if loc_match or not op_locs:
                            quality = 2
                    elif tier == "T3" and op.get("relation_hint") in (
                            "material", "material_or_cost", "field_target"):
                        if set(op_locs) == set(v_locs):
                            quality = 4
        elif typ == "place":
            pl = parsed.get("place") or {}
            opl = op.get("place") or {}
            if tier == "T0":
                if label == op.get("label"):
                    quality = 0
            elif pl.get("loc") == opl.get("loc") and pl.get("player") == opl.get(
                    "player"):
                quality = 0 if pl.get("seq") == opl.get("seq") else 1
        elif typ == "position":
            if parsed.get("position") == op.get("position"):
                quality = 0
            elif tier in ("T2", "T3") and parsed.get("position") is not None:
                quality = 3
        elif typ in ("yes", "no"):
            if parsed.get("prefix") == typ:
                if not op.get("value") or parsed.get("value") == op.get("value"):
                    quality = 0
        elif typ == "option":
            if parsed.get("prefix") == "option" and parsed.get("value") == op.get(
                    "value"):
                quality = 0
        if quality is not None:
            penalty = sum(1 for c in v_codes if c in protected)
            if typ in ("select", "select_sum", "unselect_pick"):
                penalty += sum(1 for c in v_codes if c in protected)
            out.append((vi, quality, penalty))
    out.sort(key=lambda x: (x[1], x[2], x[0]))
    return out
