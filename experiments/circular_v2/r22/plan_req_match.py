"""Requirement matching implementation for applying one hyperedge."""
from collections import Counter

from . import card_meta as CM
from .plan_state import (_add_count, _remove_count, _patterns_match, copy_state, state_key)
from .plan_reqs import _sel_ok, _selection_variants


def match_requirements(reqs, state, outputs_detail=None, max_branches=8):
    variants = [(copy_state(state), [])]
    for req in reqs:
        k = req.get("kind")
        cnt = int(req.get("count") or 1)
        new_variants = []
        for st, binds in variants:
            if k == "card":
                zone, code = req.get("zone"), req.get("code")
                have = (st["cards"].get(zone) or {}).get(code, 0)
                if have < cnt:
                    continue
                if req.get("consume"):
                    _remove_count(st["cards"][zone], code, cnt)
                new_variants.append((st, binds + [{
                    "var": req.get("var"), "kind": k, "code": code,
                    "zone": zone, "count": cnt, "matched": [code],
                    "consume": bool(req.get("consume"))}]))
            elif k == "generic_card":
                zone = req.get("zone") or "mzone"
                pats = req.get("patterns") or []
                matching = {
                    code: cnt for code, cnt in
                    (st["cards"].get(zone) or {}).items()
                    if _patterns_match(code, pats)}
                if req.get("absent"):
                    if sum(matching.values()) > 0:
                        continue
                    new_variants.append((st, binds + [{
                        "var": req.get("var"), "kind": k, "zone": zone,
                        "count": 0, "matched": [], "consume": False,
                        "absent": True}]))
                    continue
                opts = [matching] if sum(matching.values()) >= cnt else []
                if not opts:
                    continue
                zone = req.get("zone") or "mzone"
                if not req.get("consume"):
                    sels = [s for s in _selection_variants(opts[0], cnt,
                                                           limit=8)
                            if _sel_ok(req, s)]
                    if not sels:
                        continue
                    picks = sorted(sels[0])
                    new_variants.append((st, binds + [{
                        "var": req.get("var"), "kind": k, "zone": zone,
                        "count": cnt, "matched": picks,
                        "consume": False}]))
                    continue
                sels = [s for s in _selection_variants(opts[0], cnt,
                                                       limit=12)
                        if _sel_ok(req, s)][:4]
                if not sels:
                    continue
                for sel in sels:
                    ns = copy_state(st)
                    for code, n in sel.items():
                        _remove_count(ns["cards"][zone], code, n)
                    new_variants.append((ns, binds + [{
                        "var": req.get("var"), "kind": k, "zone": zone,
                        "count": cnt, "matched": sorted(sel),
                        "matched_counts": sel, "consume": True}]))
            elif k == "deck_card":
                code, deck = req.get("code"), st["deck"]
                if deck.get(code, 0) < cnt:
                    continue
                if req.get("consume"):
                    _remove_count(deck, code, cnt)
                new_variants.append((st, binds + [{
                    "var": req.get("var"), "kind": k, "code": code,
                    "zone": "deck", "count": cnt, "matched": [code],
                    "consume": bool(req.get("consume"))}]))
            elif k == "deck_count":
                total = sum(st["deck"].values())
                if total < cnt:
                    continue
                removed = []
                if req.get("consume"):
                    want = []
                    for o in outputs_detail or []:
                        if o.get("kind") == "card" and (
                                o.get("from_deck") or
                                o.get("source_zone") == "deck_random"):
                            want.extend([o.get("code")] * int(o.get("count", 1)))
                    for code in want:
                        if len(removed) >= cnt:
                            break
                        if _remove_count(st["deck"], code, 1):
                            removed.append(code)
                    while len(removed) < cnt and st["deck"]:
                        code = sorted(st["deck"])[0]
                        _remove_count(st["deck"], code, 1)
                        removed.append(code)
                    st["random_used"] = True
                new_variants.append((st, binds + [{
                    "var": req.get("var"), "kind": k, "zone": "deck",
                    "count": cnt, "matched": removed,
                    "consume": bool(req.get("consume"))}]))
            elif k == "normal_summon":
                if int(st.get("normal_summon", 0)) < cnt:
                    continue
                if req.get("consume"):
                    st["normal_summon"] -= cnt
                new_variants.append((st, binds + [{
                    "var": req.get("var"), "kind": k, "count": cnt,
                    "matched": ["normal_summon"],
                    "consume": bool(req.get("consume"))}]))
            elif k == "lp":
                amt = int(req.get("amount") or req.get("count") or 0)
                if st["lp"] < amt:
                    continue
                if req.get("consume"):
                    st["lp"] -= amt
                new_variants.append((st, binds + [{
                    "var": req.get("var"), "kind": k, "amount": amt,
                    "matched": [f"lp:{amt}"],
                    "consume": bool(req.get("consume"))}]))
            elif k == "effect_use":
                key = req.get("key")
                if key in (st.get("used_effects") or []):
                    continue
                if req.get("consume"):
                    st["used_effects"].append(key)
                new_variants.append((st, binds + [{
                    "var": req.get("var"), "kind": k, "key": key,
                    "matched": [key], "consume": bool(req.get("consume"))}]))
            else:
                new_variants.append((st, binds))
        if not new_variants:
            return []
        # dedupe by state key, keep first bindings
        ded, seen = [], set()
        for st, binds in new_variants:
            sk = state_key(st)
            if sk in seen:
                continue
            seen.add(sk)
            ded.append((st, binds))
            if len(ded) >= max_branches:
                break
        variants = ded
    return variants
