"""Cross-opening variation tests for auto-extracted local templates."""
import random
from collections import Counter

from ..card_data import FILLERS
from .core import lucina_spec, ELF_CAND
from .template_chain import run_template_chain
from .template_exec import template_goal_check


def _clone(spec):
    out = dict(spec)
    for k in ("hand", "deck", "extra", "mzone", "szone", "fzone", "grave"):
        if k in out and isinstance(out[k], list):
            out[k] = [dict(x) if isinstance(x, dict) else x for x in out[k]]
    out["forbidden"] = set(spec.get("forbidden", ()))
    return out


def _counts(rec):
    statuses = []
    for r in rec.get("records", ()):
        statuses.append(r.get("status"))
        for u in r.get("unit_results", ()):
            statuses.append("unit:" + str(u.get("status")))
    fail = [r for r in rec.get("records", ())
            if r.get("status") not in ("ok", "fallback_units")]
    adaptations = []
    declined = 0
    steps = 0
    for r in rec.get("records", ()):
        adaptations.extend(r.get("adaptations") or [])
        declined += r.get("declined_count", 0)
        steps += len(r.get("steps") or [])
        for u in r.get("unit_results", ()):
            adaptations.extend(u.get("adaptations") or [])
            declined += u.get("declined_count", 0)
            steps += len(u.get("steps") or [])
    return {"statuses": Counter(statuses), "failures": fail,
            "adaptations": adaptations, "declined_count": declined,
            "steps_executed": steps}


def _variant_targets(base_spec, templates_obj):
    chain = (templates_obj or {}).get("chain") or []
    deck = {int(c) for c in base_spec.get("deck", ())}
    extra = {int(c) for c in base_spec.get("extra", ())}
    starter = int(base_spec.get("hand", (0,))[0])

    def deck_pre(block):
        pre = block.get("preconditions") or {}
        return sorted(int(r["code"]) for r in pre.get("required_presence", ())
                      if r.get("loc") == "deck" and int(r["code"]) in deck)

    first_deck = deck_pre(chain[0]) if chain else []
    material = first_deck[0] if first_deck else next(iter(sorted(deck)))
    second_deck = deck_pre(chain[1]) if len(chain) > 1 else []
    missing = second_deck[-1] if second_deck else material
    extra_missing = None
    for block in reversed(chain):
        pre = block.get("preconditions") or {}
        req = list(pre.get("required_extra", ()))
        if not req:
            req = [int(r["code"]) for r in pre.get("required_presence", ())
                   if r.get("loc") == "extra"]
        if req:
            extra_missing = sorted(set(int(c) for c in req))[0]
            break
    if extra_missing is None:
        extra_missing = sorted(extra)[-1] if extra else None
    actor_codes = []
    for block in chain:
        for ent in block.get("entries", ()):
            code = ent.get("code")
            if code and ent.get("prefix") == "spsummon" and \
                    ent.get("codes") and int(code) in deck:
                actor_codes.append(int(code))
    if not actor_codes:
        for block in chain:
            for ent in block.get("entries", ()):
                code = ent.get("code")
                if code and ent.get("prefix") == "activate" and \
                        ent.get("codes") and int(code) in deck:
                    actor_codes.append(int(code))
    optional_candidates = [c for c in sorted(set(actor_codes))
                           if c != starter and c != material]
    optional = optional_candidates[0] if optional_candidates else material
    return {"starter": starter, "material": material,
            "missing": missing, "extra_missing": extra_missing,
            "optional": optional}


def build_variants(base_spec, templates_obj=None):
    targets = _variant_targets(base_spec, templates_obj)
    starter = targets["starter"]
    material = targets["material"]
    missing = targets["missing"]
    extra_missing = targets["extra_missing"]
    optional = targets["optional"]
    variants = []

    def add(name, desc, mutate):
        s = _clone(base_spec)
        mutate(s)
        variants.append({"name": name, "description": desc, "spec": s})

    def deck_order(s):
        rng = random.Random(9907)
        rng.shuffle(s["deck"])

    add("base", "program-discovered base opening", lambda s: None)
    add("deck_order_changed", "same hand, different deck order", deck_order)

    def other_hand(s):
        s["hand"] = [starter] + list(FILLERS[4:8])
        s["forbidden"] = set(FILLERS)

    add("other_hand_fillers", "same starter, different other hand cards",
        other_hand)

    def hand_order(s):
        s["hand"] = list(reversed(s["hand"]))

    add("hand_order_changed", "same cards, different hand order", hand_order)

    def extra_optional(s):
        s["hand"] = list(s["hand"]) + [optional]

    add("extra_optional_activation",
        "extra optional-effect hand copy adds activations", extra_optional)

    def material_in_hand(s):
        hand = [starter, material]
        hand.extend(list(FILLERS[:3]))
        s["hand"] = hand
        s["deck"] = [c for c in s["deck"] if int(c) != material]

    add("partial_material_in_hand",
        "template material already in hand and absent from deck; "
        "search unit skipped", material_in_hand)

    def missing_target(s):
        s["deck"] = [c for c in s["deck"] if int(c) != missing]

    add("deck_missing_search_target",
        "required deck card absent; affected chain stops gracefully",
        missing_target)

    def zone_occupied(s):
        s["mzone"] = [{"code": 89631139, "position": 1, "sequence": 0}]

    add("monster_zone_occupied",
        "leftmost monster zone occupied before opening", zone_occupied)

    def remove_extra(s):
        s["extra"] = [c for c in s["extra"] if int(c) != extra_missing]

    add("extra_deck_content_changed",
        "required extra deck card removed", remove_extra)
    return variants


def run_variations(templates_obj, base_spec=None, root=None, corpus=None,
                   script_source="lua"):
    base_spec = base_spec or lucina_spec(ELF_CAND)
    chain = templates_obj.get("chain", ())
    unit_templates = templates_obj.get("unit_templates")
    rows = []
    for var in build_variants(base_spec, templates_obj):
        rec = run_template_chain(
            chain, var["spec"], root=root, corpus=corpus,
            script_source=script_source, allow_skip=True,
            unit_templates=unit_templates, fallback_units=True)
        info = _counts(rec)
        goal = template_goal_check(rec["final_state"])
        row = {
            "variant": var["name"], "description": var["description"],
            "blocks_total": rec["blocks_total"],
            "blocks_applied": rec["blocks_applied"],
            "completed_all": rec["completed_all"],
            "goal": goal,
            "fully_succeeded": bool(goal.get("full_endboard")),
            "steps_executed": info["steps_executed"],
            "declined_count": info["declined_count"],
            "adaptation_count": len(info["adaptations"]),
            "adaptations": info["adaptations"][:8],
            "status_counts": dict(info["statuses"]),
            "precondition_failures": [
                {"id": r.get("id"), "status": r.get("status"),
                 "failures": r.get("precondition_failures")}
                for r in rec.get("records", ())
                if r.get("precondition_failures")],
            "failure_blocks": [r.get("id") for r in info["failures"]],
            "final_state": rec["final_state"],
        }
        rows.append(row)
    return {
        "schema": "r7_template_variations_v1",
        "base_source": "program-discovered B plan prefix",
        "variants": rows,
    }
