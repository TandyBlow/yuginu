"""Functional equivalence classes from observed generic resource requirements."""
import json
from collections import defaultdict

from . import card_meta as CM
from . import decks_map as DM
from . import paths
from . import plan_apply as PA
from . import plan_state as PS
from . import resources as RS
from ..r16 import decks as DK


def _universe(tag, db):
    yd = DK.parse_ydk(str(DM.DECKS[tag]["deck"]))
    codes = set(yd.get("main") or []) | set(yd.get("extra") or [])
    for t in db.get("tactics") or []:
        for r in list(t.get("P") or []) + list(t.get("C") or []):
            if r.get("code"):
                codes.add(int(r["code"]))
        for o in t.get("O") or []:
            if o.get("code"):
                codes.add(int(o["code"]))
    return sorted(codes)


def _generic_reqs(db):
    out = []
    for t in db.get("tactics") or []:
        for r in list(t.get("P") or []) + list(t.get("C") or []):
            if r.get("kind") == "generic_card" and not r.get("absent"):
                zone = r.get("zone") or "mzone"
                pats = tuple(sorted(set(r.get("patterns") or [])))
                key = (zone, pats, bool((r.get("material_rule") or {}).get(
                    "kind")))
                if key not in out:
                    out.append(key)
    return out


def _features(c):
    f = RS.feature(c)
    return {
        "provisions": sorted(f.get("provisions") or []),
        "flags": sorted(k for k, v in (f.get("flags") or {}).items() if v),
        "generic_credit": bool(f),
    }


def analyze(tag):
    db = json.loads((paths.OUT / "db" / f"{tag}.json").read_text(
        encoding="utf-8"))
    cards = _universe(tag, db)
    reqs = _generic_reqs(db)
    vectors = {}
    for c in cards:
        cp = set(CM.patterns(c))
        vec = []
        for zone, pats, _ in reqs:
            vec.append(all(p in cp for p in pats if not p.startswith(
                "zone:")))
        vectors[c] = tuple(vec)
    groups = defaultdict(list)
    for c, v in vectors.items():
        groups[v].append(c)
    classes = []
    for v, cs in sorted(groups.items(), key=lambda kv: (-len(kv[1]),
                                                        kv[1][:1])):
        if len(cs) < 2:
            continue
        names = [CM.name(c) for c in cs]
        flags = {c: _features(c) for c in cs}
        fsets = {json.dumps(flags[c], sort_keys=True,
                            ensure_ascii=False) for c in cs}
        fprov = {tuple(flags[c]["provisions"]) for c in cs}
        if len(fsets) == 1:
            cat = "context_equivalent"
        elif len(fprov) == 1:
            cat = "extra_cost_or_benefit"
        else:
            cat = "conditional_or_extra_effect"
        classes.append({
            "category": cat, "n": len(cs), "cards": cs, "names": names,
            "matched_requirements": sum(1 for x in v if x),
            "total_generic_requirements": len(v),
            "features_differ": len(fsets) > 1,
            "provisions": [sorted(set().union(*[set(flags[c]["provisions"])
                                                for c in cs]))],
        })
    # one-way: A's satisfied vector strict subset of B's (B substitutes A)
    one_way = []
    sorted_cards = sorted(cards, key=lambda c: (-sum(vectors[c]), c))
    for i, a in enumerate(sorted_cards):
        va = vectors[a]
        if not any(va):
            continue
        for b in sorted_cards[i + 1:]:
            vb = vectors[b]
            if all(x <= y for x, y in zip(va, vb)) and va != vb:
                one_way.append({
                    "specialized": a, "general": b,
                    "specialized_name": CM.name(a),
                    "general_name": CM.name(b),
                })
                if len(one_way) >= 30:
                    break
        if len(one_way) >= 30:
            break
    # material-only: extra-deck monsters only referenced by generic material
    concrete = set()
    material_only = []
    for t in db.get("tactics") or []:
        for r in list(t.get("P") or []) + list(t.get("C") or []):
            if r.get("kind") in ("card", "deck_card") and r.get("code"):
                concrete.add(int(r["code"]))
    for c in cards:
        if CM.is_extra_deck(c) and c not in concrete:
            material_only.append({"code": c, "name": CM.name(c)})
    # counterfactual planner checks: matching vs nonmatching cards
    subst_tests = []
    seen_req = set()
    for t in db.get("tactics") or []:
        for r in t.get("C") or []:
            if r.get("kind") != "generic_card" or r.get("consume") is not True:
                continue
            if r.get("material_rule"):
                continue
            key = (r.get("zone"), tuple(r.get("patterns") or []))
            if key in seen_req:
                continue
            req_cards = [c for c in cards if PS._patterns_match(
                c, r.get("patterns") or [])]
            non_cards = [c for c in cards if not PS._patterns_match(
                c, r.get("patterns") or [])]
            if not req_cards or not non_cards:
                continue
            seen_req.add(key)
            zone = r.get("zone") or "mzone"
            edge = {"inputs_detail": [], "consumes_detail": [
                {"kind": "generic_card", "zone": zone,
                 "patterns": r.get("patterns") or [], "count": 1,
                 "consume": True, "var": "v0"}],
                "outputs_detail": [], "bindings": [], "restrictions": []}
            st = PS.initial_state({"deck": [], "hand": [], "extra": []})
            st["cards"].setdefault(zone, {})[req_cards[0]] = 1
            ok_match = bool(PA.apply_edge(edge, st))
            st2 = PS.initial_state({"deck": [], "hand": [], "extra": []})
            st2["cards"].setdefault(zone, {})[non_cards[0]] = 1
            ok_non = bool(PA.apply_edge(edge, st2))
            subst_tests.append({
                "zone": zone, "patterns": r.get("patterns"),
                "accepted": req_cards[0], "accepted_name": CM.name(
                    req_cards[0]), "planner_accept": ok_match,
                "rejected": non_cards[0], "rejected_name": CM.name(
                    non_cards[0]), "planner_reject": not ok_non,
            })
            if len(subst_tests) >= 12:
                break
        if len(subst_tests) >= 12:
            break
    n_unique = sum(1 for v in groups.values() if len(v) == 1)
    out = {
        "deck": tag, "n_cards": len(cards), "n_generic_reqs": len(reqs),
        "n_equivalence_classes": len(classes),
        "n_cards_in_nontrivial_classes": sum(len(c["cards"])
                                             for c in classes),
        "n_unique_vector_cards": n_unique,
        "classes": classes[:80],
        "one_way_examples": one_way,
        "material_only": material_only[:50],
        "not_substitutable": sorted(concrete)[:80],
        "substitution_tests": subst_tests,
        "engine_substitution_evidence": (
            "zhanji_composed_win.json replays real ocgcore win after plan "
            "chooses material codes not identical to source tactic sample; "
            "generic requirements and dynamic output bindings are verified "
            "by original-engine replay."),
    }
    paths.write_json(paths.OUT / f"equivalence_{tag}.json", out)
    return out
