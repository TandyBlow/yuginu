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


def _uniq(deck):
    return sorted(set(deck.get("main") or []) | set(deck.get("extra") or []))


def _identity_match(cids, filt):
    out = []
    for c in cids:
        i = ID.identity(c)
        if i.get("missing"):
            continue
        if ID.match_filter(i, filt or {}):
            out.append(int(c))
    return out


def card_demand_edges(deck, scanned=None):
    """Static directed edges: provider -> beneficiary (with evidence)."""
    cards = _uniq(deck)
    scanned = scanned or {c: RS.scan_card(c, deck) for c in cards}
    edges = defaultdict(lambda: defaultdict(list))

    def add(src, dst, kind, ev):
        if src == dst:
            return
        edges[int(src)][int(dst)].append({"kind": kind, "evidence": ev})

    # provider is fetched / summoned / sent by another card
    for j in cards:
        sc = scanned[j]
        for a in sc.get("accessed_by") or ():
            i = int(a["card"])
            if i not in scanned:
                continue
            add(i, j, "fetched_by",
                {"accessor": i, "effect": a.get("eid"),
                 "supply": a.get("kind"), "zones": a.get("zones")})
    # provider matches a hand-cost filter or board/target requirement
    for j in cards:
        cs = EP.card_semantics(j)
        for e in cs.get("effects") or ():
            hf = RS._hand_cost_filter(e)
            if hf is not None:
                filt = hf
                if RS.MAT_empty(filt) or ID.filter_empty(filt):
                    continue
                for i in _identity_match(cards, filt):
                    add(i, j, "hand_cost_partner",
                        {"beneficiary_effect": e.get("eid"),
                         "filter": ID.describe_filter_zh(filt)})
            for d in e.get("demands") or ():
                k = d.get("kind")
                if k not in ("have_zone", "target_zone", "consume_zone"):
                    continue
                filt = d.get("filter") or {}
                if ID.filter_empty(filt):
                    continue
                zone = ",".join(d.get("zones") or ["hand"])
                for i in _identity_match(cards, filt):
                    if i == int(j) and d.get("exclude_self"):
                        continue
                    add(i, j, "board_target",
                        {"beneficiary_effect": e.get("eid"),
                         "zone": zone,
                         "filter": ID.describe_filter_zh(filt)})
    return edges


def material_edges(deck, scanned=None):
    cards = _uniq(deck)
    scanned = scanned or {c: RS.scan_card(c, deck) for c in cards}
    edges = defaultdict(lambda: defaultdict(list))
    for i, sc in scanned.items():
        for t in sc.get("material_matches") or ():
            j = int(t.get("extra") or 0)
            if j:
                edges[int(i)][j].append(
                    {"kind": "material_for_extra",
                     "evidence": {"extra": j, "text": t.get("text"),
                                  "materials": t.get("kind")}})
    return edges


def build_matrix(deck, scanned=None):
    cards = _uniq(deck)
    if scanned is None:
        scanned = {c: RS.scan_card(c, deck) for c in cards}
    edges = card_demand_edges(deck, scanned)
    med = material_edges(deck, scanned)
    for i, row in med.items():
        for j, evs in row.items():
            edges[i][j].extend(evs)
    matrix = {}
    for i in cards:
        for j in cards:
            evs = edges.get(int(i), {}).get(int(j))
            if evs:
                matrix["%d>%d" % (i, j)] = {
                    "provider": int(i), "beneficiary": int(j),
                    "provider_name": ID.name(i),
                    "beneficiary_name": ID.name(j),
                    "kinds": sorted({e["kind"] for e in evs}),
                    "evidence": evs[:6]}
    return {"cards": cards, "edges": matrix,
            "out_degree": {str(c): sum(len(v) for v in edges.get(int(c), {}).values())
                           for c in cards},
            "in_degree": {str(c): sum(1 for i in cards
                                      for e in edges.get(int(i), {}).get(int(c), []))
                          for c in cards}}


def find_hyperedges(deck, scanned=None):
    cards = _uniq(deck)
    scanned = scanned or {c: RS.scan_card(c, deck) for c in cards}
    out = []
    for j in cards:
        sc = scanned[j]
        cs = EP.card_semantics(j)
        for e in cs.get("effects") or ():
            hf = RS._hand_cost_filter(e)
            if hf is not None:
                filt = hf
                if RS.MAT_empty(filt) or ID.filter_empty(filt):
                    continue
                mem = _identity_match(cards, filt)
                if mem:
                    out.append({"kind": "hand_cost_partner", "target": int(j),
                                "target_name": ID.name(j), "effect": e.get("eid"),
                                "members": mem, "condition": "in hand",
                                "filter": ID.describe_filter_zh(filt)})
            for s in e.get("supplies") or ():
                if s.get("kind") not in ("search", "summon", "send_to_grave",
                                         "to_hand", "set", "place_field"):
                    continue
                filt = s.get("filter") or {}
                if ID.filter_empty(filt):
                    continue
                mem = _identity_match(cards, filt)
                if mem:
                    out.append({"kind": "supply_targets", "target": int(j),
                                "target_name": ID.name(j), "effect": e.get("eid"),
                                "supply": s.get("kind"),
                                "zones": s.get("zones") or [],
                                "members": mem,
                                "filter": ID.describe_filter_zh(filt)})
        for t in sc.get("material_matches") or ():
            ex = int(t.get("extra") or 0)
            if ex:
                out.append({"kind": "material_for_extra", "target": int(j),
                            "target_name": ID.name(j), "extra": ex,
                            "extra_name": ID.name(ex),
                            "members": [int(j)], "condition": t.get("text")})
    seen, uniq = set(), []
    for h in out:
        key = (h["kind"], h["target"], h.get("effect"), h.get("supply"),
               tuple(h.get("members") or ()))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(h)
    return uniq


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
