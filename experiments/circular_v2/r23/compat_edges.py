"""Directed compatibility edges and target hyperedges."""
from collections import defaultdict

from . import effect_parse as EP
from . import identity as ID
from . import role_scan as RS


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
