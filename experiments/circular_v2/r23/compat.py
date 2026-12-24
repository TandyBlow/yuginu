"""Directional compatibility matrix, hyperedges and resource conflicts."""
from collections import defaultdict

from . import decks as DK
from . import effect_parse as EP
from . import identity as ID
from . import materials as MAT
from . import role_scan as RS
from . import roles as RL

CONFLICT_ZH = {
    "normal_summon": "通常召唤权竞争",
    "same_name_hopt": "同名/同效果使用次数竞争",
    "deck_target_overlap": "卡组目标重叠",
    "extra_material_overlap": "额外素材候选重叠",
    "emz_slot": "额外怪兽区域竞争",
    "generic_hand_cost": "手牌消耗重叠",
}
KIND_ZH = {
    "fetched_by": "被对方检索/调度",
    "search_target": "可作为检索目标",
    "summon_target": "可作为特召目标",
    "send_target": "可作为送墓目标",
    "hand_cost_partner": "可支付手牌条件",
    "material_for_extra": "可作为额外素材",
    "board_target": "可满足场上要求",
}


from .compat_edges import (_identity_match, _uniq, build_matrix,
                           card_demand_edges, find_hyperedges,
                           material_edges)

def resource_conflicts(deck, scanned=None):
    cards = _uniq(deck)
    scanned = scanned or {c: RS.scan_card(c, deck) for c in cards}
    out = []
    names = {c: ID.name(c) for c in cards}
    main_counts = DK.counts(deck.get("main") or [])
    for c, n in sorted(main_counts.items()):
        if n > 1:
            out.append({"category": "same_name_hopt", "cards": [c],
                        "description": "%s 同名投入 %d 张，受同名卡每回合一次限制" %
                                       (names[c], n)})
    hopt_map = defaultdict(set)
    for c in cards:
        for e in EP.card_semantics(c).get("effects") or ():
            hk = e.get("hopt_key")
            if hk:
                hopt_map[hk].add(c)
    for hk, cs in sorted(hopt_map.items()):
        if len(cs) > 1:
            out.append({"category": "same_name_hopt", "cards": sorted(cs),
                        "description": "共享效果使用次数键 %s" % hk})
    # normal summon competition: cards that want the normal summon as a start
    ns = []
    for c in cards:
        sc = scanned[c]
        if not sc.get("normal_summonable"):
            continue
        cs = EP.card_semantics(c)
        wants_ns = any(
            (e.get("trigger_subject_self") and
             any("SUMMON" in str(x) for x in (e.get("trigger_events") or ())))
            or (e.get("active") and "hand" in (e.get("zones") or []) and
                RS._hand_cost_filter(e) is not None)
            for e in cs.get("effects") or ())
        if wants_ns:
            ns.append(c)
    if len(ns) > 1:
        out.append({"category": "normal_summon", "cards": ns,
                    "description": "这些卡以通召作为展开起点，同一回合共享一次通召权",
                    "pair_count": len(ns) * (len(ns) - 1) // 2})
    # shared deck targets grouped by the target card
    by_target = defaultdict(set)
    for c in cards:
        for a in scanned[c].get("accessed_by") or ():
            t = int(a["card"])
            if t in names:
                by_target[t].add(c)
    for t, cs in sorted(by_target.items()):
        if len(cs) > 1:
            out.append({"category": "deck_target_overlap", "cards": sorted(cs),
                        "target": t, "target_name": names[t],
                        "description": "多张卡都依赖卡组目标：%s" % names[t]})
    extras = sorted(set(deck.get("extra") or []))
    links = [c for c in extras if ID.identity(c)["flags"].get("link")]
    if len(links) > 1:
        out.append({"category": "emz_slot", "cards": links,
                    "description": "多只连接怪兽竞争额外怪兽区域与素材",
                    "pair_count": len(links) * (len(links) - 1) // 2})
    # overlapping material pools for extra deck monsters
    mat_pool = {}
    for ex in extras:
        spec = EP.card_semantics(ex).get("materials") or {}
        mem = set()
        for p in spec.get("parts") or ():
            for c in cards:
                if MAT.part_matches(ID.identity(c), p):
                    mem.add(c)
        if mem:
            mat_pool[ex] = mem
    ex_keys = sorted(mat_pool)
    for a_i in range(len(ex_keys)):
        for b_i in range(a_i + 1, len(ex_keys)):
            a, b = ex_keys[a_i], ex_keys[b_i]
            ov = mat_pool[a] & mat_pool[b]
            if len(ov) >= 2 and (mat_pool[a] <= mat_pool[b] or
                                 mat_pool[b] <= mat_pool[a]):
                out.append({"category": "extra_material_overlap",
                            "cards": [a, b],
                            "overlap": sorted(ov),
                            "description": "额外怪兽素材候选高度重叠：%s / %s" %
                                           (names[a], names[b])})
    gh = []
    for c in cards:
        for e in EP.card_semantics(c).get("effects") or ():
            hf = RS._hand_cost_filter(e)
            if hf is not None and RS.MAT_empty(hf):
                gh.append(c)
                break
    if len(gh) > 1:
        out.append({"category": "generic_hand_cost", "cards": sorted(set(gh)),
                    "description": "多张卡以任意手牌为代价，会重叠消耗同一手牌池"})
    return out


def analyze_compat(deck, scanned=None, roles_map=None):
    cards = _uniq(deck)
    if scanned is None:
        scanned = {c: RS.scan_card(c, deck) for c in cards}
    mat = build_matrix(deck, scanned)
    hyper = find_hyperedges(deck, scanned)
    conflicts = resource_conflicts(deck, scanned)
    return {"deck": None, "cards": cards, "matrix": mat,
            "hyperedges": hyper, "conflicts": conflicts,
            "conflict_category_zh": CONFLICT_ZH, "kind_zh": KIND_ZH}
