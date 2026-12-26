"""P5 exhaustive 1-5 card component multiset experiment (CLI)."""
import argparse
import itertools
import json

from experiments.circular_v2.r251 import cards as C

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import paths as P


def enumerate_multisets(max_size=5, cap=3):
    out = []
    comps = list(DK.COMPONENT_CIDS)
    for n in range(1, int(max_size) + 1):
        for tup in itertools.combinations_with_replacement(comps, n):
            if all(tup.count(c) <= cap for c in set(tup)):
                out.append(list(tup))
    return out


def conditional_fillers(pool, n=4):
    ex = set(DK.COMPONENT_CIDS) | set(DK.EXTRA_CORE) | set(DK.EXTRA_UNLOCK)
    out = []
    for cid in pool.query({"race_groups": [{"bits": 8}],
                           "attr_groups": [{"bits": 16}],
                           "type_groups": [{"mask": 1}]}, zone="DECK"):
        cid = int(cid)
        if cid in ex or cid in out:
            continue
        out.append(cid)
        if len(out) >= n:
            break
    return out


def build_deck(pool, cond_fillers):
    neutral = DK.neutral_fillers(pool, 60)
    main = []
    for c in DK.COMPONENT_CIDS:
        main += [int(c)] * 3
    main += [int(c) for c in cond_fillers]
    fi = 0
    while len(main) < 40:
        main.append(int(neutral[fi % len(neutral)]))
        fi += 1
    fillers = [int(c) for c in neutral[:fi]]
    extra = list(DK.EXTRA_CORE) + list(DK.EXTRA_UNLOCK) * 2
    deck = {"name": "r25102_component40", "main": main, "extra": extra,
            "fillers": fillers}
    return deck, neutral[:fi], cond_fillers


def make_jobs(deck, multisets, neutral, cond, expansions, time_limit,
              route_cap):
    jobs = []
    for mi, ms in enumerate(multisets):
        size = len(ms)
        pad = 5 - size
        modes = {
            "strict": (list(ms) + [int(c) for c in neutral[:pad]],
                       [int(c) for c in neutral[:pad]]),
            "cost_only": (list(ms) + [int(c) for c in neutral[:pad]],
                          [int(c) for c in neutral[:pad]]),
            "conditional": (list(ms) + [int(c) for c in cond[:pad]], []),
        }
        for mode, (hand, inert) in modes.items():
            jobs.append({
                "job_id": "%05d|%s" % (mi, mode), "tag": mode,
                "hand_name": "ms_%05d" % mi, "multiset": list(ms),
                "deck": deck, "hand": [int(c) for c in hand],
                "opts": {"inert_cids": inert,
                         "inert_mode": "cost_only" if mode == "cost_only"
                         else "strict"} if inert else {},
                "max_depth": 8, "max_expansions": int(expansions),
                "time_limit": float(time_limit), "max_states": 500,
                "route_cap": int(route_cap), "experiment": "P5:" + mode,
            })
    return jobs


def compact(r):
    agg = r.get("aggregate") or {}
    routes = r.get("routes") or []
    route = routes[0] if routes else {}
    ms = r.get("multiset") or []
    hand = r.get("hand") or []
    roles = agg.get("role_sets") or {}
    keep_roles = {}
    for c in set(hand) | set(ms) | {s for s in (agg.get("ever_used") or [])}:
        if str(c) in roles:
            keep_roles[str(c)] = roles[str(c)]
    return {
        "job_id": r.get("job_id"), "mode": r.get("tag"),
        "multiset": ms, "hand": hand, "status": r.get("status"),
        "n_states": r.get("n_states"),
        "stats": {k: (r.get("stats") or {}).get(k) for k in
                  ("expanded", "visited", "seconds", "stop_reason",
                   "dedup_merges", "dominated_prunes")},
        "ever_used": agg.get("ever_used") or [],
        "hand_cards_used": agg.get("hand_cards_used") or [],
        "hand_cards_never_used": agg.get("hand_cards_never_used") or [],
        "first_steps": agg.get("first_steps") or {},
        "roles": keep_roles,
        "normal_unused_states": agg.get("normal_unused_states"),
        "max_field_count": agg.get("max_field_count"),
        "max_hand_count": agg.get("max_hand_count"),
        "max_grave_count": agg.get("max_grave_count"),
        "locks_possible": agg.get("locks_possible") or [],
        "route": {
            "route_id": route.get("route_id"), "depth": route.get("depth"),
            "normal_used": route.get("normal_used"),
            "final_zones": route.get("final_zones"),
            "deck_used": route.get("deck_used"),
            "extra_used": route.get("extra_used"),
            "units": route.get("units"),
            "legal_units": route.get("legal_units"),
            "conditional_units": route.get("conditional_units"),
            "steps": route.get("steps"),
        } if route else None,
    }


def aggregate_records(cfgs, multisets):
    by_comp = {str(c): {"in_hand_hands": 0, "starter_hands": 0,
                        "used_hands": 0, "never_used_hands": 0,
                        "deck_target_hands": 0, "multi_role_hands": 0,
                        "examples_roles": [], "examples_conflict": []}
               for c in DK.COMPONENT_CIDS}
    single = {}
    for cfg in cfgs:
        ms = cfg["multiset"]
        if len(ms) == 1:
            single.setdefault(str(ms[0]), {}).setdefault(cfg["mode"], []).append(
                {"status": cfg["status"], "fields": (
                    (cfg.get("route") or {}).get("final_zones") or {}).get(
                        "field"),
                 "ever_used": cfg.get("ever_used")})
        roles = cfg.get("roles") or {}
        for c in set(ms):
            key = str(c)
            row = by_comp[key]
            row["in_hand_hands"] += 1
            r = roles.get(key) or {}
            first_cards = {k.split(":")[1] for k in
                           (cfg.get("first_steps") or {})
                           if k.split(":")[1].isdigit() or
                           k.split(":")[1].lstrip("-").isdigit()}
            if key in first_cards:
                row["starter_hands"] += 1
                if len(row["examples_roles"]) < 4:
                    row["examples_roles"].append(
                        {"multiset": ms, "mode": cfg["mode"],
                         "first_steps": cfg.get("first_steps")})
            if c in (cfg.get("ever_used") or []):
                row["used_hands"] += 1
            if c in (cfg.get("hand_cards_never_used") or []):
                row["never_used_hands"] += 1
            if len([k for k in r if k in ("normal_summon", "activate",
                                          "trigger", "search", "discard",
                                          "materials", "cost", "targets")]) >= 2:
                row["multi_role_hands"] += 1
            deck_used = (cfg.get("route") or {}).get("deck_used") or {}
            if int(deck_used.get(key, 0)) > 0:
                row["deck_target_hands"] += 1
                if len(row["examples_conflict"]) < 4:
                    row["examples_conflict"].append(
                        {"multiset": ms, "mode": cfg["mode"],
                         "roles": r, "deck_used": deck_used,
                         "final_field": (
                             (cfg.get("route") or {}).get("final_zones") or {}
                         ).get("field")})
    return {"by_component": by_comp, "single_card_modes": single}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--expansions", type=int, default=120)
    ap.add_argument("--time-limit", type=float, default=2.0)
    ap.add_argument("--route-cap", type=int, default=1)
    ap.add_argument("--max-size", type=int, default=5)
    ap.add_argument("--out", default="component_hands.json")
    ap.add_argument("--md", default="COMPONENT_HANDS_REPORT.md")
    ap.add_argument("--engine-verify", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    cond = conditional_fillers(pool, 4)
    deck, neutral, cond = build_deck(pool, cond)
    multisets = enumerate_multisets(args.max_size, 3)
    jobs = make_jobs(deck, multisets, neutral, cond, args.expansions,
                     args.time_limit, args.route_cap)
    print("multisets=%d jobs=%d" % (len(multisets), len(jobs)), flush=True)
    results = EU.parallel_map(jobs, workers=args.workers, progress=200)
    cfgs = []
    for j, r in zip(jobs, results):
        r = dict(r)
        r["multiset"] = j["multiset"]
        r["hand"] = j["hand"]
        cfgs.append(compact(r))
    agg = aggregate_records(cfgs, multisets)
    out = {"n_multisets": len(multisets), "n_jobs": len(jobs),
           "condition_fillers": cond, "neutral_fillers": neutral,
           "deck_id": DK.deck_id(deck),
           "deck": {"main": deck["main"], "extra": deck["extra"]},
           "budgets": {"expansions": args.expansions,
                       "time_limit": args.time_limit,
                       "max_depth": 8, "route_cap": args.route_cap},
           "aggregate": agg, "records": cfgs}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"multisets": len(multisets), "jobs": len(jobs),
                      "strict_exhausted": sum(
                          1 for c in cfgs if c["mode"] == "strict" and
                          c["status"] == "EXHAUSTED_COMPLETE")},
                     ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 刻魔 7 组件 1-5 张多重集实验（R25.10.2 P5）", "",
             "- 多重集数: %d，实验次数: %d" % (out["n_multisets"],
                                             out["n_jobs"]),
             "- 预算: `%s`" % json.dumps(out["budgets"]),
             "- 条件中性填充卡: `%s`" % out["condition_fillers"],
             "- 注意: 每次求解有预算上限；未穷尽状态标记为 BUDGET_EXHAUSTED/"
             "DEPTH_BOUNDED，仅代表预算内结果。", "",
             "## 组件角色聚合", "",
             "| 组件 | 在手手牌数 | 首步可用 | 实际使用 | 未使用 | 同时作为卡组目标 | 多角色 |",
             "|---|---|---|---|---|---|---|"]
    for cid, row in out["aggregate"]["by_component"].items():
        lines.append("| %s %s | %s | %s | %s | %s | %s | %s |" % (
            cid, DK.name_of(int(cid)), row["in_hand_hands"],
            row["starter_hands"], row["used_hands"],
            row["never_used_hands"], row["deck_target_hands"],
            row["multi_role_hands"]))
    lines += ["", "## 单卡上手（strict 模式）", ""]
    for cid, modes in out["aggregate"]["single_card_modes"].items():
        s = (modes.get("strict") or [{}])[0]
        lines.append("- %s: status=%s field=%s ever_used=%s" % (
            DK.name_of(int(cid)), s.get("status"), s.get("fields"),
            s.get("ever_used")))
    lines += ["", "## 违反简单角色分类的例子（同卡既上手又作为卡组目标/多角色）", ""]
    for cid, row in out["aggregate"]["by_component"].items():
        lines.append("### %s %s" % (cid, DK.name_of(int(cid))))
        lines.append("```json")
        lines.append(json.dumps(row["examples_conflict"],
                                ensure_ascii=False)[:1800])
        lines.append("```")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
