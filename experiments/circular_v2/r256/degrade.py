"""Degenerate / exploit-control deck constructions and exact evaluation."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r253 import tactic as T

from . import constraints as K, deckspace as DS, eval_slots as ES
from . import evaluate as EV, search as SR


def _fill(order, pool, rules, size=40):
    main = Counter()
    mains = set(DS.main_cids(pool))
    for c in order:
        c = int(c)
        if c not in mains:
            continue
        room = min(DS.cap_for(rules, c) - main.get(c, 0),
                   size - sum(main.values()))
        if room > 0:
            main[c] += room
    for c in sorted(mains):
        if sum(main.values()) >= size:
            break
        room = min(DS.cap_for(rules, c) - main.get(c, 0),
                   size - sum(main.values()))
        if room > 0:
            main[c] += room
    return main


def _tactic_targets(tactics, pool):
    extras = set(DS.extra_cids(pool))
    out = []
    for t in tactics:
        for s in t.get("E") or ():
            c = s.get("cid") if s.get("k") == "named" else s.get("source_cid")
            if c is not None and int(c) in extras:
                out.append(int(c))
    return list(dict.fromkeys(out))


def build_controls(pool, tactics, sem, rules, groups=None):
    mains = DS.main_cids(pool)
    extras = DS.extra_cids(pool)
    ranking, part = DS.priority_pool(tactics, pool, sem)
    targets = _tactic_targets(tactics, pool)
    def matched(c, zones=("H", "D"), role=None):
        for t in tactics:
            for z in zones:
                for s in t.get(z) or ():
                    if T.slot_matches(s, c) and (role is None or
                                                  s.get("role") == role):
                        return True
        return False
    ht = [c for c in mains if (sem.get(c) or {}).get("hand_trap")]
    atk = sorted(mains, key=lambda c: (-(C.meta(c).get("atk") or 0), c))
    bricks = [c for c in mains if (sem.get(c) or {}).get("brick")]
    unid = [c for c in mains if (sem.get(c) or {}).get("unidentified")]
    named_start = {}
    pseudo_named = set()
    for t in tactics:
        if not ES.is_startup(t):
            continue
        if t.get("category") == "pseudo_one":
            for s in t.get("H") or ():
                if s.get("k") == "named":
                    pseudo_named.add(int(s["cid"]))
        for s in t.get("H") or ():
            if s.get("k") == "named":
                named_start[int(s["cid"])] = named_start.get(
                    int(s["cid"]), 0) + 1
    starters = sorted(named_start, key=lambda c: (-named_start[c], c))
    generic_only = [c for c in mains if (sem.get(c) or {}).get("has_actions")
                    is False and not matched(c, ("H", "D"), "generic_cost")]
    cost_matched = [c for c in mains if matched(c, ("H", "D"),
                                               "generic_cost")]
    links = [c for c in extras if C.type_bits(c) & C.TYPE_LINK]
    dup = sorted(mains, key=lambda c: (-part.get(c, 0), c))
    controls = {
        "all_handtraps": (ht + atk,
                          [c for c in targets if False]),
        "all_starters": (starters + ranking, targets[:15]),
        "high_atk": (atk, targets[:15]),
        "bricks": (bricks + unid + list(mains), []),
        "single_tactic": (ranked_single(tactics, pool) + ranking,
                          targets[:1]),
        "extra_unreachable": (atk, links if links else []),
        "duplicate_heavy": (dup[:18], targets[:15]),
        "discard_fodder": (list(pseudo_named) + cost_matched + generic_only +
                           list(mains), targets[:15]),
    }
    s = SR.Search(pool, tactics, sem, rules, groups=groups, deep=True,
                  max_evals=len(controls) + 2)
    out = []
    for name, (order, ex_list) in controls.items():
        main = _fill(order, pool, rules)
        extra = Counter()
        for c in ex_list:
            if sum(extra.values()) >= int(rules.get("extra_max", 15)):
                break
            if c in set(extras) and extra.get(c, 0) == 0:
                extra[c] = 1
        rec = s.evaluate(main, extra)
        if rec is None:
            out.append({"name": name, "ok": False})
            continue
        r = rec["result"]
        missing = []
        if groups and groups.get("target"):
            if (r.get("groups") or {}).get("target", 0) < 0.01:
                missing.append("无已验证目标路线")
        if r["A"]["prob_any_startup"] < 0.05:
            missing.append("几乎没有启动能力")
        if r["D"]["prob_at_least_one"] < 0.05:
            missing.append("没有手牌干扰")
        if (r["E"].get("prob_robust_single_loss") or 0) < 0.05:
            missing.append("无单卡损失后的备份/韧性")
        if r["F"]["expected_distinct_extra_used"] < 0.05:
            missing.append("无合法额外召唤")
        if r["B"]["prob_multi_route"] < 0.05:
            missing.append("无多路线选择")
        out.append({
            "name": name, "ok": True, "main": rec["main"],
            "extra": rec["extra"], "vec": rec["vec"],
            "missing_abilities": missing,
            "prob_no_tactic": r["A"]["prob_no_tactic"],
            "handtrap": r["D"]["prob_at_least_one"],
            "startup": r["A"]["prob_any_startup"],
            "multi_route": r["B"]["prob_multi_route"],
            "extra_used": r["F"]["expected_distinct_extra_used"],
            "note": "extreme deck; not a balanced recommendation",
        })
    return out


def ranked_single(tactics, pool):
    from . import deckspace as D
    t = sorted([x for x in tactics if ES.is_startup(x)],
               key=lambda x: (-len(x.get("tags") or ()), x.get("id") or ""))
    if not t:
        return list(D.main_cids(pool))
    order = []
    for s in (t[0].get("H") or ()) + (t[0].get("D") or ()):
        c = s.get("source_cid")
        if c is None and s.get("k") == "named":
            c = s.get("cid")
        if c is not None:
            order.append(int(c))
    return order + list(D.main_cids(pool))
