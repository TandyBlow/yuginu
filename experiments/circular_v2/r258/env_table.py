"""Environment opportunity/impact table from real-engine probe caches."""
from collections import Counter

from experiments.circular_v2.r258 import cache as CA, cardinfo as CI
from experiments.circular_v2.r258 import handtrap as HT, paths as P
from experiments.circular_v2.r258 import prob as PR
from experiments.circular_v2.r258.env_filter import HT_filter_match

DEFAULT_ENVS = ("yaosheng", "zhanji")


def load_env_probe(env):
    path = P.OUT / "cache" / ("env_probe_%s.json" % env)
    if not path.exists():
        raise FileNotFoundError("run env_probe for %s first: %s" %
                                (env, path))
    return P.read_json(path)


def build_table(envs=DEFAULT_ENVS):
    table = {"schema": "r258_env_table_v1", "envs": {}, "versions": {}}
    for env in envs:
        doc = load_env_probe(env)
        cards = {}
        group_cids = set()
        for g in doc.get("groups") or ():
            n = max(1, int(g.get("n_routes") or 0))
            for cid in g.get("watch") or ():
                cid = int(cid)
                group_cids.add(str(cid))
                offered_routes = int((g.get("routes_with_offer") or {}).get(
                    str(cid), 0))
                offered_windows = int((g.get("offered_windows") or {}).get(
                    str(cid), 0))
                cards[str(cid)] = {
                    "cid": cid, "n_route_samples": n,
                    "offered_routes": offered_routes,
                    "offered_windows": offered_windows,
                    "P_legal_route": offered_routes / n,
                    "windows_per_route": offered_windows / n,
                    "resolve_rate": None, "impact_rate": None,
                    "interrupt_rate": None, "loss_rate": None,
                    "gain_rate": None, "same_endboard_rate": None,
                    "branch_samples": 0, "mean_unknown_ratio": None,
                    "draw_total": 0,
                    "activation_success_rate": None,
                    "zero_benefit_rate": None,
                }
        for cid_s, st in (doc.get("branch_cards") or {}).items():
            cid = int(cid_s)
            row = cards.setdefault(str(cid), {"cid": cid})
            for k in ("n_samples", "offered_samples", "branch_samples",
                      "P_legal_route", "activation_success_rate",
                      "resolve_rate", "zero_benefit_rate",
                      "same_endboard_rate", "interrupt_rate", "loss_rate",
                      "gain_rate", "impact_rate", "draw_total",
                      "mean_unknown_ratio"):
                if k == "P_legal_route" and cid_s in group_cids:
                    continue
                row[k] = st.get(k)
            row["cid"] = cid
        table["envs"][env] = {
            "version": doc.get("version"),
            "n_natural": doc.get("n_natural"),
            "starters_discovered": doc.get("starters_discovered"),
            "cards": cards,
            "natural_route_summary": doc.get("natural_route_summary"),
            "specified_routes": doc.get("specified_routes"),
            "groups": [{"watch": g.get("watch"), "n_routes": g.get("n_routes"),
                        "windows_total": g.get("windows_total"),
                        "offered_windows": g.get("offered_windows"),
                        "routes_with_offer": g.get("routes_with_offer"),
                        "mean_windows": (g.get("route_summary") or {}).get(
                            "mean_windows"),
                        "truncated": (g.get("route_summary") or {}).get(
                            "truncated")}
                       for g in doc.get("groups") or ()],
            "branch_detail": doc.get("branch_detail"),
        }
        table["versions"][env] = doc.get("version")
    return table


def card_support(cid, deck_counts, capability=None):
    """Generic deck-level support check for activation resource needs."""
    cap = capability or HT.capability(cid)
    res = cap.get("resolution") or {}
    needs = cap.get("resource_requirements") or []
    for n in needs:
        if n.get("kind") not in ("require", "require_target", "require_field"):
            continue
        zones = set(n.get("zones") or ())
        if zones & {"mzone", "szone", "field"}:
            matches = [c for c in deck_counts
                       if int(c) != int(cid) and HT_filter_match(int(c),
                                                                 n.get("filter"))]
            if not matches:
                return False
        if "deck" in zones:
            if not any(HT_filter_match(int(c), n.get("filter"))
                       for c in deck_counts):
                return False
        if "grave" in zones:
            if not any(HT_filter_match(int(c), n.get("filter"))
                       for c in deck_counts if int(c) != int(cid) or True):
                return False
    return True


def deck_metrics(deck_counts, table, env, hand_size=5):
    counts = Counter({int(k): int(v) for k, v in deck_counts.items()
                      if int(v) > 0})
    cards = (table.get("envs") or {}).get(env, {}).get("cards") or {}
    ht_cards, legal_cards, impact_cards, rows = [], [], [], {}
    legal_items, resolve_items, impact_items = [], [], []
    unknown_copies = ht_copies = 0
    for cid, n in sorted(counts.items()):
        cap = HT.capability(cid)
        if not cap.get("handtrap_like"):
            continue
        supported = card_support(cid, counts, cap)
        st = cards.get(str(cid)) or {}
        lr = st.get("P_legal_route")
        ir = st.get("impact_rate")
        rr = st.get("resolve_rate")
        if not supported:
            lr = 0.0 if lr is not None else None
            ir = 0.0 if ir is not None else None
            rr = 0.0 if rr is not None else None
        ht_copies += n
        if lr is None or (lr and lr > 0 and ir is None and supported):
            unknown_copies += n
        if lr and lr > 0:
            legal_cards.append(cid)
            legal_items.append((cid, lr))
            if rr is not None:
                resolve_items.append((cid, lr * rr))
            if ir is not None:
                impact_items.append((cid, lr * ir))
            elif not supported:
                impact_items.append((cid, 0.0))
        if lr and lr > 0 and ir and ir > 0:
            impact_cards.append(cid)
        p1 = PR.p_card_at_least(counts, cid, 1, hand_size)
        p2 = PR.p_card_at_least(counts, cid, 2, hand_size)
        rows[str(cid)] = {
            "cid": cid, "name": cap.get("name"), "count": n,
            "supported": supported, "categories": cap.get("categories"),
            "interference_effect": cap.get("interference_effect"),
            "indirect_interference": cap.get("indirect_interference"),
            "P_have": p1, "P_hold_ge2": p2,
            "P_legal_route": lr, "resolve_rate": rr, "impact_rate": ir,
            "duplicate_marginal": p2["probability"] - p1["probability"],
            "env_probe": st,
            "P_legal_sampled": (p1["probability"] * lr
                                if lr is not None else None),
            "P_resolve_sampled": (p1["probability"] * lr * rr
                                  if lr is not None and rr is not None
                                  else None),
            "P_impact_sampled": (p1["probability"] * lr * ir
                                 if lr is not None and ir is not None
                                 else None),
        }
        ht_cards.append(cid)
    p_have = PR.p_at_least(counts, ht_cards, 1, hand_size)
    p_legal = PR.union_items_prob(counts, legal_items, hand_size)
    p_resolve = PR.union_items_prob(counts, resolve_items, hand_size)
    p_impact = PR.union_items_prob(counts, impact_items, hand_size)
    p_have_p = p_have["probability"]
    return {
        "env": env, "hand_size": hand_size, "deck_size": sum(counts.values()),
        "handtrap_cards": rows,
        "P_have_any_handtrap": p_have,
        "P_legal_any_measured": p_legal,
        "P_resolve_any_measured": p_resolve,
        "P_impact_any_measured": p_impact,
        "P_legal_given_have": (p_legal["probability"] / p_have_p
                               if p_have_p else None),
        "P_resolve_given_have": (p_resolve["probability"] / p_have_p
                                 if p_have_p else None),
        "P_impact_given_have": (p_impact["probability"] / p_have_p
                                if p_have_p else None),
        "unknown_handtrap_copies": unknown_copies,
        "handtrap_copies": ht_copies,
        "unknown_handtrap_fraction": (unknown_copies / ht_copies
                                      if ht_copies else 0.0),
        "legal_cards": sorted(legal_cards),
        "impact_cards": sorted(impact_cards),
        "duplicates": {str(c): PR.duplicate_tradeoff(counts, c, hand_size)
                       for c in sorted(set(ht_cards))},
    }
