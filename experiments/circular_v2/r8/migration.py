"""Cross-opening template migration and variant construction."""
from collections import Counter

from ..r7.templates_r7 import extract_templates
from .migration_exec import (enrich_facts, replay_abstract_plan,
                             run_template_replay)
from .migration_cont import (abstract_from_snapshot, continue_plan_on_session,
                             full_research, template_plus_replan)

__all__ = [
    "enrich_facts", "extract_route_templates", "replay_abstract_plan",
    "run_template_replay", "abstract_from_snapshot",
    "continue_plan_on_session", "template_plus_replan", "full_research",
    "pick_template", "make_variants",
]


def extract_route_templates(spec, entries, facts, source, lengths=(1, 2, 3)):
    return extract_templates(
        spec, entries, None, facts=enrich_facts(facts),
        source_tag="r8_independent_route", lengths=lengths,
        chain_block=100, root=source.root, corpus=source.corpus)


def pick_template(tpl_data, spec, goal):
    chain = list(tpl_data.get("chain") or ())
    if chain:
        return chain[0]
    cands = list(tpl_data.get("templates") or ())
    if not cands:
        cands = list(tpl_data.get("unit_templates") or ())
    cands = [t for t in cands
             if (t.get("unit_range") or [1])[0] == 0]
    if not cands:
        return None
    return max(cands, key=lambda t: len(t.get("entries") or ()))


def template_applicability(tpl, spec):
    pre = (tpl or {}).get("preconditions") or {}
    hand = Counter(int(c) for c in spec.get("hand", ()))
    extra = Counter(int(c) for c in spec.get("extra", ()))
    reasons = []
    for r in pre.get("required_presence") or ():
        if r.get("loc") == "hand" and hand[int(r["code"])] <= 0:
            reasons.append(f"missing_hand:{r['code']}")
        if r.get("loc") == "extra" and extra[int(r["code"])] <= 0:
            reasons.append(f"missing_extra:{r['code']}")
    for code in pre.get("required_extra") or ():
        if extra[int(code)] <= 0:
            reasons.append(f"missing_extra:{code}")
    return {"applicable": not reasons, "reasons": reasons}


def make_variants(spec, tactic):
    variants = []
    fillers = [int(c) for c in spec.get("forbidden", ()) if
               int(c) in set(int(x) for x in spec.get("hand", ()))]
    deck_codes = [int(c) for c in spec.get("deck", ())]
    hand = [int(c) for c in spec.get("hand", ())]
    if fillers and deck_codes:
        card = next((c for c in deck_codes if c not in fillers), None)
        if card is not None:
            v = dict(spec)
            h = list(hand)
            h[h.index(fillers[0])] = card
            v["hand"] = h
            d = list(spec["deck"])
            d.remove(card)
            v["deck"] = d
            variants.append(("same_starter_diff_hand", v))
    for item in (tactic.get("deck_requirements", {}).get("cards") or []):
        code = int(item["code"])
        if code not in deck_codes:
            continue
        cnt = deck_codes.count(code)
        for n in sorted({max(0, cnt - 1), max(0, cnt - 2), 0}):
            if n >= cnt:
                continue
            v = dict(spec)
            arr, kept = [], 0
            for x in deck_codes:
                if x == code and kept >= n:
                    continue
                if x == code:
                    kept += 1
                arr.append(x)
            v["deck"] = arr
            variants.append((f"deck_{code}_copies_{cnt}_to_{n}", v))
        break
    v = dict(spec)
    v["deck"] = list(reversed(deck_codes))
    variants.append(("reversed_deck_order", v))
    if fillers:
        v = dict(spec)
        v["mzone"] = [{"code": fillers[0], "sequence": 2, "position": 1}]
        variants.append(("center_occupied", v))
    v = dict(spec)
    v["seed"] = int(spec.get("seed", 7)) + 17
    variants.append(("different_seed_order", v))
    return variants
