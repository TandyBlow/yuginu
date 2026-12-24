"""Full R23 deck analysis: role tables, compatibility, extra linkage, odds."""
import csv
import time
from collections import Counter

from . import cache as CA
from . import compat as CP
from . import decks as DK
from . import extra_deck as ED
from . import identity as ID
from . import paths
from . import probability as PR
from . import role_scan as RS
from . import roles as RL


def _role_rows(deck, roles_map, scanned):
    rows = []
    main_counts = Counter(int(c) for c in deck.get("main") or [])
    extra_counts = Counter(int(c) for c in deck.get("extra") or [])
    for c in sorted(set(main_counts) | set(extra_counts)):
        r = roles_map.get(str(c)) or {}
        roles = r.get("roles") or {}
        rows.append({
            "card": c, "name": ID.name(c),
            "zone": "main" if c in main_counts else "extra",
            "count": main_counts.get(c, extra_counts.get(c, 0)),
            "identity": ID.describe_zh(ID.identity(c)),
            "roles": {k: v.get("status") for k, v in roles.items()},
            "role_conditions": {k: v.get("conditions") or []
                                for k, v in roles.items()
                                if v.get("conditions")},
            "starter": bool(r.get("starter")),
            "extender": bool(r.get("extender")),
            "overall_status": r.get("overall_status"),
            "semantic_status": r.get("semantic_status"),
            "unmodeled": (r.get("unmodeled") or [])[:8],
            "unknown_triggers": r.get("unknown_triggers") or [],
            "contexts_effective": {k: v.get("effective")
                                   for k, v in (r.get("contexts") or {}).items()},
        })
    return rows


def _pick_extra_change(deck, roles_map, extra_struct, scanned):
    extras = sorted(set(deck.get("extra") or []))
    if not extras:
        return None, None
    score = {}
    for ex in extras:
        s = 0
        for c in deck.get("main") or []:
            sc = scanned.get(int(c)) or {}
            for a in sc.get("accessed_by") or ():
                if int(a.get("card") or 0) == ex:
                    s += 1
        s += len(extra_struct["extras"].get(ex, {}).get("example_combos") or [])
        score[ex] = s
    remove = max(extras, key=lambda x: (score[x], -x))
    pool = []
    for other in DK.all_decks().values():
        for c in other.get("extra") or []:
            c = int(c)
            if c in extras:
                continue
            if ID.identity(c).get("missing"):
                continue
            pool.append(c)
    add = sorted(set(pool))[0] if pool else None
    best = None
    for cand in sorted(set(pool)):
        spec = ED.EP.card_semantics(cand).get("materials") or {}
        hits = 0
        for p in spec.get("parts") or ():
            for c in deck.get("main") or []:
                if ED.MAT.part_matches(ID.identity(c), p):
                    hits += 1
        if hits and (best is None or hits > best[0]):
            best = (hits, cand)
    if best:
        add = best[1]
    return remove, add


def analyze_deck(name, depth=4, budget=260, choice_cap=4,
                 include_extra_impact=True, save=True, jobs=1, use_cache=True):
    t0 = time.time()
    deck = DK.load_deck(name)
    cards = sorted(set(deck.get("main") or []) | set(deck.get("extra") or []))
    scanned = {int(c): RS.scan_card(int(c), deck) for c in cards}
    roles_map = CA.compute_roles(name, deck, cards, depth=depth,
                                 budget=budget, choice_cap=choice_cap,
                                 jobs=jobs, use_cache=use_cache)
    t_roles = time.time() - t0
    comp = CP.analyze_compat(deck, scanned)
    ex_struct = ED.extra_structure(deck)
    t1 = time.time()
    prob = PR.exact_opening(deck, roles_map)
    samp = PR.sample_opening(deck, roles_map, samples=1000, seed=23)
    prob_cmp = PR.compare_exact_sample(prob, samp)
    t_prob = time.time() - t1
    impact = None
    if include_extra_impact:
        remove, add = _pick_extra_change(deck, roles_map, ex_struct, scanned)
        if remove is not None and add is not None:
            try:
                impact = ED.extra_impact(deck, remove, add, roles_map=roles_map,
                                         depth=max(3, depth - 1),
                                         budget=max(160, budget - 80),
                                         choice_cap=choice_cap)
            except Exception as exc:
                impact = {"error": repr(exc), "remove": remove, "add": add}
    rows = _role_rows(deck, roles_map, scanned)
    result = {
        "deck": name, "label": paths.DECK_LABELS.get(name, name),
        "main_count": len(deck.get("main") or []),
        "extra_count": len(deck.get("extra") or []),
        "cards": rows, "roles": roles_map,
        "compat": comp, "extra_structure": ex_struct,
        "extra_impact": impact,
        "probability": {"exact": prob, "sample": samp,
                        "exact_vs_sample": prob_cmp},
        "timing_sec": {"roles": round(t_roles, 2),
                       "total": round(time.time() - t0, 2),
                       "probability": round(t_prob, 2)},
        "note": "未知/未建模状态保留；未观测路径不视为无价值。",
    }
    if save:
        save_deck_outputs(result)
    return result



from .deck_report import render_deck_md, save_deck_outputs
