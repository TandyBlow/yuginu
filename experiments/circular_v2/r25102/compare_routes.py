"""P3 same-hand route comparison: Wei vs Lurrie and controls (CLI)."""
import argparse
import json

from experiments.circular_v2.r251 import cards as C

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import paths as P

COMPONENTS = set(DK.COMPONENT_CIDS)


def universal_deck(pool, hands):
    fillers = DK.neutral_fillers(pool, 80)
    hand_cards = {int(c) for h in hands.values() for c in h}
    generic = sorted(c for c in hand_cards if c not in COMPONENTS)
    main = []
    for c in DK.COMPONENT_CIDS:
        main += [int(c)] * 3
    for c in generic:
        main.append(int(c))
    need = 40 - len(main)
    fl = [int(c) for c in fillers if int(c) not in generic][:need]
    main += fl
    extra = list(DK.EXTRA_CORE) + list(DK.EXTRA_UNLOCK) * 2
    return {"name": "r25102_universal_component_deck", "main": main,
            "extra": extra, "fillers": sorted(set(int(c) for c in fillers))}, fillers


def base_opts(hand, fillers, mode="strict", extra_opts=None):
    inert = [int(c) for c in hand if int(c) in set(int(x) for x in fillers)]
    o = {"inert_cids": inert, "inert_mode": mode}
    if extra_opts:
        o.update(extra_opts)
    return o


def make_jobs(deck, hands, fillers, expansions, time_limit, route_cap):
    jobs = []
    for hname, hand in hands.items():
        mode = "cost_only" if hname.startswith("B_") else "strict"
        base = base_opts(hand, fillers, mode)
        configs = {
            "A_wei_only": dict(base, forbid_use=[{"cid": 97651498,
                                                  "zone": "any"}]),
            "B_lurrie_only": dict(base, forbid_use=[{"cid": 96576187,
                                                     "zone": "any"}]),
            "C_both_free": dict(base),
            "E_block_both": dict(base, forbid_use=[
                {"cid": 96576187, "zone": "any"},
                {"cid": 97651498, "zone": "any"}]),
            "no_normal": dict(base, no_normal_summon=True),
            "no_extra": dict(base, allow_extra=False),
        }
        forbid_card = next((int(c) for c in hand if int(c) != 98567237
                            and int(c) not in set(int(x) for x in fillers)
                            and int(c) not in COMPONENTS), None)
        if forbid_card is None:
            forbid_card = next((int(c) for c in hand
                                if int(c) not in COMPONENTS), int(hand[-1]))
        configs["forbid_hand_card"] = dict(
            base, forbid_use=[{"cid": forbid_card, "zone": "any"}])
        for cname, opts in configs.items():
            jobs.append({
                "job_id": "%s|%s" % (hname, cname), "tag": cname,
                "hand_name": hname, "deck": deck, "hand": list(hand),
                "opts": opts, "max_depth": 12,
                "max_expansions": int(expansions),
                "time_limit": float(time_limit), "max_states": 3000,
                "route_cap": int(route_cap), "experiment": "P3:" + cname,
            })
        for pname, pref in (("prefix_wei", EU.prefix_wei()),
                            ("prefix_lurrie", EU.prefix_lurrie())):
            jobs.append({
                "job_id": "%s|%s" % (hname, pname), "tag": pname,
                "hand_name": hname, "deck": deck, "hand": list(hand),
                "opts": dict(base), "prefix": pref, "prefix_at_start": True,
                "max_depth": 12, "max_expansions": int(expansions),
                "time_limit": float(time_limit), "max_states": 3000,
                "route_cap": int(route_cap), "experiment": "P3:" + pname,
            })
    return jobs


def light_fiend_grave_count(pool, route):
    g = (route.get("final_zones") or {}).get("grave") or {}
    n = 0
    for cid, cnt in g.items():
        m = C.meta(int(cid))
        if C.is_monster(int(cid)) and int(m.get("attribute") or 0) == 16 \
                and int(m.get("race") or 0) == 8:
            n += int(cnt)
    return n


def summarize(pool, rec):
    routes = rec.get("routes") or []
    units, legal = {}, {}
    tags = set()
    for r in routes:
        for tag, n in (r.get("units") or {}).items():
            units[tag] = max(units.get(tag, 0), int(n))
            tags.add(tag)
        for tag, n in (r.get("legal_units") or {}).items():
            legal[tag] = max(legal.get(tag, 0), int(n))
    for k in rec.get("quick_capability_union") or []:
        s = str(k)
        if s.startswith("tag:"):
            parts = s.split(":")
            if len(parts) >= 3:
                tags.add(parts[1] + ":" + parts[2])
    hand_counts = [sum((r.get("final_zones") or {}).get("hand", {}).values())
                   for r in routes]
    field_counts = [sum((r.get("final_zones") or {}).get("field", {}).values())
                    for r in routes]
    lf_grave = [light_fiend_grave_count(pool, r) for r in routes]
    extra_targets = sorted({int(k) for r in routes
                            for k in (r.get("extra_used") or {})})
    mat_sigs = sorted({tuple(sorted(int(x) for x in (s.get("materials") or ())))
                       for r in routes for s in (r.get("steps") or [])
                       if s.get("materials")})
    seq_sigs = sorted({tuple(s.get("op") for s in (r.get("steps") or []))
                       for r in routes})
    return {
        "status": rec.get("status"), "stats": rec.get("stats"),
        "n_routes": len(routes), "unit_max": units,
        "legal_unit_max": legal, "tag_union": sorted(tags),
        "normal_unused_possible": any(not r.get("normal_used")
                                      for r in routes),
        "max_hand_remaining": max(hand_counts) if hand_counts else None,
        "max_field_count": max(field_counts) if field_counts else None,
        "max_grave_light_fiends": max(lf_grave) if lf_grave else None,
        "extra_targets_used": extra_targets,
        "distinct_material_sets": len(mat_sigs),
        "distinct_step_sequences": len(seq_sigs),
        "prefix_satisfied_states": rec.get("prefix_satisfied_states"),
        "aggregate": {k: (rec.get("aggregate") or {}).get(k)
                      for k in ("ever_used", "ops", "max_field_count",
                                "max_hand_count", "max_grave_count",
                                "hand_cards_never_used")},
        "routes": routes,
    }


def dominance(a, b):
    """Strict dominance over reachable capability tags and resource maxima."""
    if not a or not b or not a.get("n_routes") or not b.get("n_routes"):
        return None
    if not set(b["tag_union"]).issubset(set(a["tag_union"])):
        return False
    for t in set(a["tag_union"]) | set(b["tag_union"]):
        if int((a["unit_max"] or {}).get(t, 0)) < int((b["unit_max"] or {}).get(t, 0)):
            return False
    axes = ("normal_unused_possible", "max_hand_remaining", "max_field_count",
            "max_grave_light_fiends")
    va = [int(bool(a.get(x))) if isinstance(a.get(x), bool) else int(a.get(x) or 0)
          for x in axes]
    vb = [int(bool(b.get(x))) if isinstance(b.get(x), bool) else int(b.get(x) or 0)
          for x in axes]
    if any(x < y for x, y in zip(va, vb)):
        return False
    return any(x > y for x, y in zip(va, vb)) or \
        set(a["tag_union"]) != set(b["tag_union"])


def build_report(pool, results, hands):
    by = {}
    for r in results:
        by.setdefault(r["hand_name"], {})[r["tag"]] = summarize(pool, r)
    rel = {}
    for h, cfgs in by.items():
        rel[h] = {}
        a = cfgs.get("A_wei_only")
        b = cfgs.get("B_lurrie_only")
        if a and b:
            rel[h]["A_dominates_B"] = dominance(a, b)
            rel[h]["B_dominates_A"] = dominance(b, a)
            rel[h]["incomparable"] = not (
                rel[h]["A_dominates_B"] or rel[h]["B_dominates_A"])
    return {"hands": by, "relations": rel}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--hand", default="")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=1000)
    ap.add_argument("--time-limit", type=float, default=25.0)
    ap.add_argument("--route-cap", type=int, default=6)
    ap.add_argument("--out", default="route_compare.json")
    ap.add_argument("--md", default="ROUTE_COMPARISON.md")
    ap.add_argument("--engine-verify", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    fillers = DK.neutral_fillers(pool, 80)
    hands = EU.hand_types(pool, fillers)
    if args.hand:
        hc = [int(x) for x in args.hand.split(",") if x.strip()]
        hands = {"custom": hc}
    deck, fills = universal_deck(pool, hands)
    jobs = make_jobs(deck, hands, fills, args.expansions, args.time_limit,
                     args.route_cap)
    results = EU.parallel_map(jobs, workers=args.workers)
    report = build_report(pool, results, hands)
    out = {"config_definition": {
        "A": "forbid Lurrie 97651498 use", "B": "forbid Wei 96576187 use",
        "C": "free search (both allowed)",
        "D": "free full concrete-deck search; identical to C under a "
             "concrete deck, C is reused as D",
        "E": "forbid both Wei and Lurrie"},
        "deck": deck, "hands": hands, "job_count": len(jobs),
        "relations": report["relations"], "results": report["hands"]}
    P.write_json(args.out, out)
    md = render_md(out)
    P.write_text(args.md, md)
    print(json.dumps({"jobs": len(jobs), "hands": len(hands),
                      "out": args.out}, ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 相同起手下魏丝与路里对照（R25.10.2 P3）", "",
             "配置定义: `%s`" % json.dumps(out["config_definition"],
                                          ensure_ascii=False), "",
             "严格支配按可达能力标签、HOPT 去重单位数、通召权可用性、"
             "剩余手牌、场上怪兽数、墓地光属性恶魔族数分别比较；"
             "不把任何一项折算成分数。", ""]
    for h, cfgs in out["results"].items():
        lines.append("## " + h)
        lines.append("起手: `%s`" % out["hands"][h])
        for cname in ("A_wei_only", "B_lurrie_only", "C_both_free",
                      "E_block_both", "no_normal", "forbid_hand_card",
                      "prefix_wei", "prefix_lurrie"):
            s = cfgs.get(cname)
            if not s:
                continue
            lines.append("- %s: status=%s routes=%s normal_unused=%s "
                         "hand_max=%s field_max=%s grave_LF_max=%s "
                         "units=%s" % (
                             cname, s["status"], s["n_routes"],
                             s["normal_unused_possible"],
                             s["max_hand_remaining"], s["max_field_count"],
                             s["max_grave_light_fiends"],
                             json.dumps(s["unit_max"], ensure_ascii=False)))
        rel = (out.get("relations") or {}).get(h) or {}
        lines.append("- 关系: `%s`" % json.dumps(rel, ensure_ascii=False))
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
