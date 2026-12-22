"""Delete-relaxed operator extraction for relaxed planning heuristics."""
from .core import is_extra_monster, normalize_goal
from .filters import LOCATION_BITS, card_matches_filter
from .material_combos import extra_material_combos
from .state_util import is_monster_db, is_spell_db

FACT_LOCS = ("hand", "deck", "extra", "grave", "removed", "field", "szone")


def goal_fact_items(goal):
    g = normalize_goal(goal)
    items = [("field", int(c)) for c in g["field"]]
    items += [("faceup_szone", int(c)) for c in g["faceup_szone"]]
    items += [("set_szone", int(c)) for c in g["set_szone"]]
    items += [("hand", int(c)) for c in g["hand"]]
    return items


def _short(locs):
    out = []
    for x in locs or ():
        n = LOCATION_BITS.get(x, x)
        if n == "onfield":
            out.extend(("field", "szone"))
        elif n in FACT_LOCS:
            out.append(n)
    return out


def present_facts(state):
    out = []
    for loc in ("hand", "deck", "extra", "grave", "removed"):
        for c, n in state[loc].items():
            if n > 0:
                out.append((loc, int(c)))
    for v in state["field"].values():
        out.append(("field", int(v["code"])))
    for v in state["szone"].values():
        loc = "faceup_szone" if v.get("faceup", True) else "set_szone"
        out.append((loc, int(v["code"])))
    return out


def _selection_targets(facts, sel, actor, codes):
    filt = sel.get("filter") or {}
    actor_db = (facts.get(actor) or {}).get("db")
    locs = _short(sel.get("locations"))
    out = []
    for c in codes:
        db = (facts.get(c) or {}).get("db")
        if not db:
            continue
        if card_matches_filter(db, filt, exclude_code=actor,
                               actor_db=actor_db):
            for loc in locs:
                out.append((loc, c))
    return out


def build_relaxed_ops(facts, spec=None):
    codes = [c for c in sorted(facts) if (facts[c] or {}).get("db")]
    ops = set()

    def add(pre, eff):
        ops.add((tuple(sorted(set(pre))), eff))

    for code in codes:
        fact = facts[code] or {}
        db = fact.get("db") or {}
        if fact.get("self_special"):
            add([("hand", code)], ("field", code))
        if is_monster_db(db):
            add([("hand", code)], ("field", code))
        if is_spell_db(db):
            add([("hand", code)], ("faceup_szone", code))
        if int(db.get("type", 0)) & 0x4:
            add([("hand", code)], ("set_szone", code))
        for e in fact.get("effects", ()):
            actions = e.get("actions") or ()
            src_locs = _short(e.get("source_locations"))
            if e.get("kind") == "activate" and not src_locs:
                src_locs = ["szone", "hand"]
            srcs = []
            for loc in sorted(set(src_locs)):
                code_loc = "field" if loc in ("field", "onfield") else loc
                if code_loc in FACT_LOCS:
                    srcs.append((code_loc, code))
            if not srcs:
                continue
            prods = []
            if e.get("self_return") and "to_hand" in actions:
                prods.append(([("grave", code)], ("hand", code)))
            if e.get("self_summon") and "special_summon" in actions:
                prods.append(([], ("field", code)))
            if "place_zone" in actions and e.get("selection"):
                for loc, target in _selection_targets(
                        facts, e["selection"], code, codes):
                    if loc in ("deck", "hand"):
                        out_loc = ("faceup_szone" if e.get("faceup", True)
                                   else "set_szone")
                        prods.append(([(loc, target)], (out_loc, target)))
            if "special_summon" in actions and e.get("selection"):
                for loc, target in _selection_targets(
                        facts, e["selection"], code, codes):
                    if loc in FACT_LOCS:
                        prods.append(([(loc, target)], ("field", target)))
            if "to_hand" in actions and e.get("selection"):
                for loc, target in _selection_targets(
                        facts, e["selection"], code, codes):
                    if loc in ("deck", "grave", "extra", "removed"):
                        prods.append(([(loc, target)], ("hand", target)))
            for src in srcs:
                for extra_pre, out in prods:
                    add([src] + extra_pre, out)
        proc = fact.get("procedure") or {}
        if proc.get("method") and proc.get("known") and \
                is_extra_monster(db):
            combos = extra_material_combos(facts, codes, code, max_combos=80)
            for combo in combos:
                pre = [("field", int(m)) for m in combo.get("materials", ())]
                lc = combo.get("level_change")
                if lc:
                    pre.append(("field", int(lc["code"])))
                if pre:
                    add(pre, ("field", code))
    return sorted(ops)
