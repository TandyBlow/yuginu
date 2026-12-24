"""Apply one hyperedge/tactic to a planner state with resource conservation."""
from collections import Counter

from . import card_meta as CM
from . import resources as RS
from .plan_state import _add_count, _remove_count, _patterns_match, copy_state, state_key


def _selection_variants(available, k, limit=4):
    """Yield up to limit code-multiset selections of size k."""
    items = sorted(available.items())
    out = []

    def rec(idx, left, cur):
        if len(out) >= limit:
            return
        if left == 0:
            out.append(dict(cur))
            return
        if idx >= len(items):
            return
        code, cnt = items[idx]
        max_take = min(cnt, left)
        for take in range(max_take, -1, -1):
            if take:
                cur[code] = take
            rec(idx + 1, left - take, cur)
            cur.pop(code, None)
            if len(out) >= limit:
                return

    rec(0, k, {})
    return out


def _sel_ok(req, sel):
    codes = []
    for code, n in sel.items():
        codes.extend([code] * n)
    if req.get("distinct_codes") and len(set(codes)) != len(codes):
        return False
    if req.get("same_level"):
        levels = set()
        for code in codes:
            fl = CM.type_flags(code)
            if fl.get("xyz") or fl.get("link"):
                return False
            levels.add((CM.meta(code).get("level") or 0) & 0xff)
        if len(levels) != 1:
            return False
    if req.get("link_rating"):
        target = int(req["link_rating"])
        reach = {0}
        for code in codes:
            fl = CM.type_flags(code)
            opts = {1}
            if fl.get("link"):
                lr = int(CM.meta(code).get("level") or 0) & 0xff
                if lr > 0:
                    opts.add(lr)
            reach = {r + o for r in reach for o in opts if r + o <= target}
        if target not in reach:
            return False
    return True


def _match_generic(req, st):
    zone = req.get("zone") or "mzone"
    pats = req.get("patterns") or []
    cards = st["cards"].get(zone) or {}
    matching = {code: cnt for code, cnt in cards.items()
                if _patterns_match(code, pats)}
    total = sum(matching.values())
    if total < int(req.get("count", 1)):
        return []
    return [matching]


def _ss_conflict(edge, st):
    active = [r for r in st.get("restrictions") or []
              if r.get("kind") == "special_summon_restriction"]
    if not active:
        return False
    summoned = []
    for o in edge.get("outputs_detail") or []:
        if o.get("kind") != "card" or o.get("zone") not in ("mzone", "szone"):
            continue
        if o.get("is_extra") or o.get("source_zone") == "extra" or \
                "extra_deck_monster" in set(o.get("patterns") or []):
            summoned.append(o)
    if not summoned:
        return False
    for r in active:
        allowed = r.get("allowed_race")
        if not allowed:
            continue
        for o in summoned:
            race = o.get("race") or CM.meta(o.get("code")).get("race_name")
            if race and race != allowed:
                return True
    return False


def apply_edge(edge, state, max_branches=8):
    reqs = list(edge.get("inputs_detail") or []) + \
        list(edge.get("consumes_detail") or [])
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
                    for o in edge.get("outputs_detail") or []:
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
    results = []
    edge_bindings = edge.get("bindings") or []
    for st, binds in variants:
        if _ss_conflict(edge, st):
            continue
        by_var = {}
        for b in binds:
            if b.get("kind") == "generic_card":
                cnts = b.get("matched_counts") or {
                    c: 1 for c in (b.get("matched") or [])}
                pool = []
                for c, n in sorted(cnts.items()):
                    pool.extend([c] * int(n))
                by_var[b.get("var")] = {"pool": pool, "used": 0,
                                        "matched": []}
        repl = {}
        for bnd in edge_bindings:
            if not str(bnd.get("relation") or "").endswith("_generic"):
                continue
            fv = bnd.get("from_var")
            tv = bnd.get("to_var")
            info = by_var.get(fv)
            if not info or not tv:
                continue
            if info["used"] < len(info["pool"]):
                code = info["pool"][info["used"]]
                info["used"] += 1
                info["matched"].append(code)
            else:
                code = bnd.get("code")
            repl[tv] = {"code": code, "zone": bnd.get("to_zone")}
        outs = []
        for o in edge.get("outputs_detail") or []:
            k = o.get("kind")
            if k == "card":
                cnt = int(o.get("count", 1) or 1)
                code, zone = o.get("code"), o.get("zone")
                rp = repl.get(o.get("var"))
                if rp is not None and rp.get("code") is not None:
                    code, zone = rp["code"], rp.get("zone") or zone
                _add_count(st["cards"].setdefault(zone, {}), code, cnt)
                outs.append({"var": o.get("var"), "kind": k,
                             "code": code, "zone": zone,
                             "count": cnt})
            elif k == "damage":
                amt = int(o.get("amount") or 0)
                st["opp_lp"] -= amt
                st["damage_dealt"] = st.get("damage_dealt", 0) + amt
                outs.append({"var": o.get("var"), "kind": k, "amount": amt})
            elif k == "lp_gain":
                amt = int(o.get("amount") or 0)
                st["lp"] += amt
                outs.append({"var": o.get("var"), "kind": k, "amount": amt})
            elif k == "win_damage":
                outs.append({"var": o.get("var"), "kind": k,
                             "opponent_lp": o.get("opponent_lp")})
            elif k == "card_state":
                outs.append({"var": o.get("var"), "kind": k,
                             "code": o.get("code"), "zone": o.get("zone")})
        for r in edge.get("restrictions") or []:
            if r not in st["restrictions"]:
                st["restrictions"].append(dict(r))
        results.append({
            "state": st,
            "binding": {"inputs": binds, "outputs": outs,
                        "internal_moves": [b for b in
                                           (edge.get("bindings") or [])
                                           if b.get("relation") ==
                                           "internal_move"]},
        })
    return results
