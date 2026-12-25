"""Deck resource dependency graph with hyperedges and conflicts."""
from collections import Counter, defaultdict

from . import model as M, paths as P, profile as PR
from .profile import short_summary
from .relations_builders import (_supply_relations, _need_relations,
                                 _extra_hyperedges)

def build_graph(deck):
    main_deck = [int(x) for x in deck.get("main") or ()]
    extra_deck = [int(x) for x in deck.get("extra") or ()]
    counts = Counter(main_deck + extra_deck)
    main_cids = sorted(set(main_deck))
    extra_cids = sorted(set(extra_deck))
    all_cids = sorted(set(main_cids + extra_cids))
    profiles = {c: PR.profile(c) for c in all_cids}
    rels, hys, locks, target_uses = [], [], [], defaultdict(list)
    for c in all_cids:
        pr = profiles[c]
        rels.extend(_supply_relations(pr, c, main_cids, all_cids, counts,
                                      target_uses))
        rels.extend(_need_relations(pr, c, main_cids, all_cids, counts, hys))
    _extra_hyperedges(extra_cids, main_deck, hys)
    from experiments.circular_v2.r253 import filters as FL
    for c in all_cids:
        for lk in FL.extra_locks(c):
            item = dict(lk, card=c)
            locks.append(item)
            for t in extra_cids:
                ok, _bad = FL.target_allows_locks(t, [lk])
                if not ok:
                    rels.append(M.relation(
                        c, t, "lock_conflict", variable="lock",
                        resource="extra_summon", from_zone="field",
                        to_zone="extra", consumed=False, reusable=False,
                        order_required=False, substitutable=False, legal=False,
                        via_effect=lk.get("effect") or "",
                        provenance="raw_lua", engine_status="model"))
    seen, uniq = set(), []
    for r in rels:
        k = M.edge_key(r) + (r["from_zone"], r["to_zone"],
                             r["consumed"], r["legal"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    shared = {}
    for t, uses in target_uses.items():
        provs = sorted({u["provider"] for u in uses})
        if len(provs) > 1:
            shared[str(t)] = {"name": P.name(t), "count": counts.get(t, 0),
                              "providers": provs, "uses": uses}
    set_groups, attr_groups, race_groups = defaultdict(list), defaultdict(list), defaultdict(list)
    for c in main_cids:
        p = profiles[c]
        for sc in p["setcodes"]:
            set_groups[str(sc)].append(c)
        attr_groups[str(p.get("attr_name"))].append(c)
        race_groups[str(p.get("race_name"))].append(c)
    nodes = [{"cid": c, "count": counts[c], "name": P.name(c),
              "setcodes": profiles[c]["setcodes"],
              "attribute": profiles[c].get("attr_name"),
              "race": profiles[c].get("race_name"),
              "level": profiles[c].get("level"),
              "realized": profiles[c]["outputs"]["realized"],
              "conditional": profiles[c]["outputs"]["conditional"],
              "flags": [k for k, v in profiles[c]["flags"].items() if v],
              "summary": short_summary(c)} for c in all_cids]
    return {"nodes": nodes, "relations": uniq, "hyperedges": hys,
            "locks": locks, "shared_targets": shared,
            "identity_classes": {
                "setcode": dict(set_groups), "attribute": dict(attr_groups),
                "race": dict(race_groups)},
            "stats": {"cards": len(all_cids),
                      "main_unique": len(main_cids),
                      "extra_unique": len(extra_cids),
                      "relations": len(uniq), "hyperedges": len(hys),
                      "locks": len(locks),
                      "extra_legal": sum(1 for h in hys
                                         if h["kind"] == "extra_material"
                                         and h["requirement"].get("legal")),
                      "shared_targets": len(shared),
                      "by_type": dict(Counter(r["type"] for r in uniq))}}


def load_graph(path):
    return build_graph(P.read_ydk(path))
