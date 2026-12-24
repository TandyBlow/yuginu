"""Deckbuilding structural analysis from local tactic DBs and graph."""
import json
from collections import Counter, defaultdict
from itertools import combinations

from . import card_meta as CM
from . import decks_map as DM
from . import paths
from ..r16 import decks as DK

STAGE_ROLE = {
    "search_effect": "检索", "extra_deck_summon": "额外召唤",
    "normal_summon": "通召", "deck_to_resource": "卡组送墓/资源",
    "grave_setup": "墓地准备", "body_on_field": "形成场面",
    "restriction": "自肃/限制", "interaction": "干扰",
    "from_opening": "起手动作", "multi_effect": "多效果",
    "single_decision": "单步决策",
}


def _codes(res):
    return int(res["code"]) if res.get("code") else None


def analyze(tag):
    db = json.loads((paths.OUT / "db" / f"{tag}.json").read_text(
        encoding="utf-8"))
    gr = json.loads((paths.OUT / f"graph_{tag}.json").read_text(
        encoding="utf-8"))
    yd = DK.parse_ydk(str(DM.DECKS[tag]["deck"]))
    main = Counter(yd.get("main") or [])
    extra = Counter(yd.get("extra") or [])
    tactics = db.get("tactics") or []
    card_tactics = defaultdict(list)
    card_roles = defaultdict(Counter)
    consumed_in = defaultdict(int)
    produced_in = defaultdict(int)
    hand_req_tactics = defaultdict(int)
    normal_cards = defaultdict(int)
    pair_counts = Counter()
    effect_use = defaultdict(set)
    for t in tactics:
        st = t.get("stage") or []
        roles = {STAGE_ROLE.get(s, s) for s in st}
        codes_all = set()
        for r in list(t.get("P") or []) + list(t.get("C") or []):
            c = _codes(r)
            if c:
                codes_all.add(c)
                consumed_in[c] += 1
                if r.get("zone") == "hand":
                    hand_req_tactics[c] += 1
            if r.get("kind") == "normal_summon":
                pass
            if r.get("kind") == "effect_use":
                effect_use[str(r.get("key"))].add(t["id"])
        for o in t.get("O") or []:
            c = _codes(o)
            if c:
                codes_all.add(c)
                produced_in[c] += 1
        if any(r.get("kind") == "normal_summon"
               for r in list(t.get("P") or []) + list(t.get("C") or [])):
            for r in list(t.get("P") or []) + list(t.get("C") or []):
                c = _codes(r)
                if c:
                    normal_cards[c] += 1
        for c in codes_all:
            card_tactics[c].append(t["id"])
            for role in roles:
                card_roles[c][role] += 1
        concrete = sorted({_codes(r) for r in list(t.get("P") or []) +
                           list(t.get("C") or []) if _codes(r)})
        for a, b in combinations(concrete, 2):
            pair_counts[(a, b)] += 1

    def card_rows(counter):
        return [{
            "code": c, "copies": counter[c], "name": CM.name(c),
            "tactics": len(card_tactics.get(c, [])),
            "roles": dict(card_roles.get(c, {})),
        } for c in sorted(counter, key=lambda x: (-counter[x], x))]

    all_cards = sorted(set(main) | set(extra))
    overlaps = []
    for c in all_cards:
        rs = card_roles.get(c) or {}
        if len(rs) >= 3:
            overlaps.append({
                "code": c, "name": CM.name(c), "copies": main.get(c,
                                                                   extra.get(c, 0)),
                "n_roles": len(rs), "roles": dict(rs),
                "n_tactics": len(card_tactics.get(c, [])),
            })
    overlaps.sort(key=lambda x: (-x["n_roles"], -x["n_tactics"], x["code"]))
    consumed_set = {c for c, n in consumed_in.items() if n}
    produced_set = {c for c, n in produced_in.items() if n}
    bridges = [{
        "code": c, "name": CM.name(c), "consumed_tactics": consumed_in[c],
        "produced_tactics": produced_in[c],
        "roles": dict(card_roles.get(c, {})),
    } for c in sorted(consumed_set & produced_set,
                      key=lambda x: (-(consumed_in[x] + produced_in[x]), x))]
    # resource nodes: producers and consumers, report scarce with caveat
    scarce = []
    for n in gr.get("nodes") or []:
        roles = set(n.get("roles") or [])
        if "produced" in roles and "restriction" not in n["id"]:
            scarce.append({
                "node": n["id"], "degree": n.get("degree"),
                "roles": sorted(roles),
                "sample_cards": n.get("sample_cards") or [],
                "sample_names": n.get("sample_names") or [],
                "note": "observed coverage only; low degree is not proof of "
                        "low value",
            })
    scarce.sort(key=lambda x: (x["degree"], x["node"]))
    # coverage candidates (structural, not causal necessity)
    n_root_safe = sum(1 for t in tactics if t.get("root_safe"))
    candidates = []
    for c in all_cards:
        if hand_req_tactics.get(c):
            candidates.append({
                "code": c, "name": CM.name(c), "copies": main.get(c, 0),
                "hand_req_tactics": hand_req_tactics[c],
                "fraction_root_safe": round(hand_req_tactics[c] / max(
                    1, n_root_safe), 4),
                "note": "candidate from observed tactic coverage only; "
                        "removal/wins not re-evaluated here",
            })
    candidates.sort(key=lambda x: (-x["hand_req_tactics"], x["code"]))
    subs = {}
    eqp = paths.OUT / f"equivalence_{tag}.json"
    if eqp.exists():
        eq = json.loads(eqp.read_text(encoding="utf-8"))
        for i, cl in enumerate(eq.get("classes") or []):
            for c in cl.get("cards") or []:
                subs[str(c)] = {"class": i, "category": cl.get("category"),
                                "names": cl.get("names")}
    # role index from stage buckets
    role_index = defaultdict(list)
    for t in tactics:
        for s in t.get("stage") or []:
            role_index[STAGE_ROLE.get(s, s)].append(t["id"])
    out = {
        "deck": tag,
        "main_unique": len(main), "main_total": sum(main.values()),
        "extra_unique": len(extra), "extra_total": sum(extra.values()),
        "n_tactics": len(tactics),
        "role_index_counts": {k: len(set(v)) for k, v in role_index.items()},
        "independent_providers_candidates": card_rows({
            c: produced_in[c] for c in all_cards if produced_in.get(c)}),
        "complements_pairs": [{
            "cards": list(k), "names": [CM.name(k[0]), CM.name(k[1])],
            "co_tactics": v} for k, v in pair_counts.most_common(30)],
        "normal_summon_contention_cards": card_rows(normal_cards),
        "self_lock_or_cost_tactics": sum(
            1 for t in tactics if any(r.get("kind") in (
                "cannot_ss", "special_summon_restriction", "attack_limit",
                "cannot_attack") for r in t.get("R") or [])),
        "effect_use_shared_groups": sum(1 for v in effect_use.values()
                                        if len(v) > 1),
        "overlap_cards": overlaps[:40],
        "bridge_cards": bridges[:40],
        "scarce_produced_nodes": scarce[:25],
        "must_stay_candidates": candidates[:30],
        "substitutes": {k: subs[k] for k in list(subs)[:80]},
        "limitations": ("all fields are structural coverage from the local "
                        "tactic DB; frequency/degree is not value; must-stay "
                        "and scarcity are candidate hints with unknown status "
                        "until independent removal/wins validation"),
    }
    paths.write_json(paths.OUT / f"deck_analysis_{tag}.json", out)
    return out
