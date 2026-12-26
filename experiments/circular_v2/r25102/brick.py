"""P6 brick/duplicate/entity-replacement classification (CLI)."""
import argparse
import json
from collections import Counter

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import paths as P

STATES = {
    "A": "完全无法使用", "B": "普通手牌代价", "C": "指定类型代价",
    "D": "自身效果参与展开", "E": "其他卡参与展开",
    "F": "保留为对方回合干扰", "G": "保留为后续回合资源",
    "H": "自然上手使原路线失效但存在替代路线",
    "I": "使全部已知有效路线失效", "J": "重复上手引发同名次数/资源竞争",
    "K": "上手后释放检索/堆墓/特召名额", "L": "当前预算下未找到用途"}


def _job(jid, tag, deck, hand, inert, args, exp=None):
    return {
        "job_id": jid, "tag": tag, "hand_name": tag, "deck": deck,
        "hand": [int(c) for c in hand],
        "opts": {"inert_cids": list(inert), "inert_mode": "strict"},
        "max_depth": 8, "max_expansions": exp or args.expansions,
        "time_limit": args.time_limit, "max_states": 1500,
        "route_cap": args.route_cap, "compute_capabilities": "routes",
        "experiment": "P6:" + tag}


def _compact(r):
    agg = r.get("aggregate") or {}
    routes = r.get("routes") or []
    return {
        "status": r.get("status"), "stats": r.get("stats"),
        "n_states": r.get("n_states"),
        "quick_tags": sorted({str(c).split(":")[1] + ":" + str(c).split(":")[2]
                              for c in r.get("quick_capability_union") or []
                              if str(c).startswith("tag:") and
                              len(str(c).split(":")) >= 3}),
        "best_units": r.get("best_units") or {},
        "aggregate": {
            "ever_used": agg.get("ever_used") or [],
            "hand_cards_used": agg.get("hand_cards_used") or [],
            "hand_cards_never_used": agg.get("hand_cards_never_used") or [],
            "roles": agg.get("role_sets") or {},
            "first_steps": agg.get("first_steps") or {},
            "normal_unused_states": agg.get("normal_unused_states")},
        "routes": [EU.compact_route(x) for x in routes[:args_route_cap()]],
    }


def args_route_cap():
    return 2


def _route_card_facts(pool, routes, cid):
    facts = {"activate": 0, "trigger": 0, "normal": 0, "discard": 0,
             "cost": 0, "search": 0, "materials": 0, "targets": 0,
             "other_used": 0, "cost_filtered": False, "final_hand": False,
             "final_field": False, "final_grave": False}
    for rt in routes or []:
        fz = rt.get("final_zones") or {}
        for z, key in (("hand", "final_hand"), ("field", "final_field"),
                       ("grave", "final_grave")):
            if int((fz.get(z) or {}).get(str(cid), 0)) > 0:
                facts[key] = True
        for s in rt.get("steps") or []:
            op = s.get("op")
            if s.get("card") == cid:
                if op == "activate":
                    facts["activate"] += 1
                elif op == "trigger":
                    facts["trigger"] += 1
                elif op == "normal_summon":
                    facts["normal"] += 1
            for k in ("discard", "materials", "targets", "search"):
                if cid in (s.get(k) or []):
                    facts[k] += 1
                    if s.get("card") != cid:
                        facts["other_used"] += 1
            for c in s.get("costs") or []:
                if int(c.get("cid") or -1) == cid:
                    facts["cost"] += 1
                    if s.get("card") != cid:
                        facts["other_used"] += 1
            if cid in (s.get("discard") or []) or any(
                    int(c.get("cid") or -1) == cid
                    for c in s.get("costs") or []):
                act = _step_action(pool, s)
                for m in (act or {}).get("moves") or ():
                    flt = m.get("filter") or {}
                    if m.get("op") in ("discard", "discard_effect", "send",
                                       "cost") and flt and \
                            pool.matches(cid, flt):
                        facts["cost_filtered"] = True
    return facts


def _step_action(pool, step):
    cid, eid = step.get("card"), step.get("effect")
    if cid is None or eid is None:
        return None
    for a in pool.actions(int(cid)):
        if a.get("eid") == eid:
            return a
    return None


def _quick_hand_action(pool, cid):
    for a in pool.actions(cid):
        if a.get("kind") in ("quick", "counter") and any(
                z in (a.get("zones") or []) for z in ("HAND", "SZONE",
                                                       "MZONE")):
            return True
    return False


def classify_one(pool, cid, res, inert):
    roles = ((res.get("aggregate") or {}).get("roles") or {}).get(str(cid))
    roles = roles or {}
    facts = _route_card_facts(pool, res.get("routes") or [], cid)
    used = cid in ((res.get("aggregate") or {}).get("ever_used") or [])
    states, reasons = set(), []
    status = res.get("status")
    if not used:
        if status == "EXHAUSTED_COMPLETE" and cid not in inert:
            states.add("A")
            reasons.append("穷尽所有可达状态从未使用")
        else:
            states.add("L")
            reasons.append("预算内未找到用途(status=%s)" % status)
        return {"states": sorted(states), "reasons": reasons,
                "facts": facts, "roles": roles}
    self_use = bool(facts["activate"] or facts["trigger"] or facts["normal"])
    material_or_target = bool(facts["materials"] or facts["targets"] or
                              facts["search"])
    other_use = bool(facts["other_used"] or material_or_target)
    cost_use = bool(facts["discard"] or facts["cost"])
    if self_use:
        states.add("D")
        reasons.append("自身发动/触发/通召进入路线")
    if other_use:
        states.add("E")
        reasons.append("作为其他卡的检索/素材/对象/代价参与")
    if cost_use and not self_use and not material_or_target:
        if facts["cost_filtered"]:
            states.add("C")
            reasons.append("仅作为带筛选条件的手牌代价")
        else:
            states.add("B")
            reasons.append("仅作为普通手牌代价")
    if facts["final_hand"] and _quick_hand_action(pool, cid):
        states.add("F")
        reasons.append("终场仍在手且存在快捷/干扰效果")
    tags = set(res.get("quick_tags") or [])
    units = res.get("best_units") or {}
    if (facts["final_hand"] or facts["final_grave"] or
            facts["final_field"]) and (
            "value:next_turn" in tags or units.get("value:next_turn", 0) > 0
            or "value:recycle" in tags):
        states.add("G")
        reasons.append("终场仍作为后续回合资源保留")
    return {"states": sorted(states), "reasons": reasons, "facts": facts,
            "roles": roles}


def compare_cases(pool, a, b, cid, state):
    """Compare in-hand (a) against deck-not-hand or absent (b)."""
    at = set(a.get("quick_tags") or [])
    bt = set(b.get("quick_tags") or [])
    au, bu = a.get("best_units") or {}, b.get("best_units") or {}
    a_steps = [s for r in a.get("routes") or [] for s in r.get("steps") or []]
    b_steps = [s for r in b.get("routes") or [] for s in r.get("steps") or []]
    a_no_route = not a.get("routes") or not (
        any(r.get("steps") for r in a.get("routes") or []) or at)
    b_has = bool(b.get("routes") and (
        any(r.get("steps") for r in b.get("routes") or []) or bt))
    b_search_c = any(cid in (s.get("search") or []) for s in b_steps)
    a_search_c = any(cid in (s.get("search") or []) for s in a_steps)
    a_search_other = any(x != cid for s in a_steps
                         for x in (s.get("search") or []))
    out = {}
    if a_no_route and b_has:
        out["I"] = "自然上手/替换后无可用路线，而对照有路线"
    elif b_search_c and not a_search_c and a.get("routes"):
        out["H"] = "对照从卡组使用该卡，上手后改走替代路线"
        if a_search_other or any(s.get("search") for s in a_steps):
            out["K"] = "上手后检索对象/名额释放给其他卡"
    if (a.get("aggregate") or {}).get("roles", {}).get(str(cid)) and \
            any(cid in (s.get("search") or []) for s in b_steps) and \
            not a_search_c:
        out.setdefault("K", "卡组路线检索该卡，上手路线释放该检索位")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=350)
    ap.add_argument("--time-limit", type=float, default=8.0)
    ap.add_argument("--route-cap", type=int, default=2)
    ap.add_argument("--out", default="brick_duplicate.json")
    ap.add_argument("--md", default="BRICK_AND_DUPLICATE_REPORT.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    base_deck, fillers = EU.component_deck(extra_copies=2, counts=3)
    f = [int(c) for c in fillers[:5]]
    inert = f

    def deck_without(cid):
        counts = {c: 3 for c in DK.COMPONENT_CIDS}
        counts[int(cid)] = 0
        return DK.build_component_deck(
            pool, counts=counts,
            extra=list(DK.EXTRA_CORE) + list(DK.EXTRA_UNLOCK) * 2,
            size=40, fillers=fillers)

    jobs = []

    def add(jid, hand, deck=None):
        jobs.append(_job(jid, jid, deck or base_deck, hand, inert, args))

    # single-card natural-hand vs deck-not-hand vs absent-deck
    for cid in DK.COMPONENT_CIDS:
        h = [int(cid), f[0], f[1], f[2], f[3]]
        add("nat_%d" % cid, h, base_deck)
        add("deckonly_%d" % cid, [f[0], f[1], f[2], f[3], f[4]], base_deck)
        jobs.append(_job("absent_%d" % cid, "absent_%d" % cid,
                         deck_without(cid),
                         [f[0], f[1], f[2], f[3], f[4]], inert, args))
    # rich hand and single-card removal counterfactuals
    rich = [98567237, 96576187, 97651498, f[0], f[1]]
    add("rich", rich)
    for c in (98567237, 96576187, 97651498):
        rem = list(rich)
        rem.remove(c)
        rem.append(f[2])
        add("rich_remove_%d" % c, rem)
        add("rich_deckonly_%d" % c, rem, base_deck)
    # duplicates
    for cid in (98567237, 96576187, 97651498, 60764609, 28803166, 19000848,
                71593652):
        h = [int(cid), int(cid), f[0], f[1], f[2]]
        add("dup2_%d" % cid, h)
        h3 = [int(cid), int(cid), int(cid), f[0], f[1]]
        add("dup3_%d" % cid, h3)
    # entity replacements in rich hand
    repl_pairs = [
        (96576187, 97651498), (97651498, 96576187),
        (96576187, 60764609), (96576187, 28803166),
        (96576187, 19000848), (97651498, 28803166),
        (98567237, 60764609), (98567237, 28803166),
        (60764609, 96576187), (28803166, 96576187),
        (19000848, 71593652), (71593652, 19000848),
    ]
    for a, b in repl_pairs:
        h = list(rich)
        if a in h:
            h[h.index(a)] = b
        else:
            h = [b, 98567237, 96576187, f[0], f[1]]
        add("repl_%d_to_%d" % (a, b), h)
    print("jobs=%d" % len(jobs), flush=True)
    results = EU.parallel_map(jobs, workers=args.workers, progress=25)
    raw = {}
    for j, r in zip(jobs, results):
        raw[j["job_id"]] = {"hand": j["hand"], "deck_id": DK.deck_id(j["deck"]),
                            "res": _compact(r)}
    # classify rich hand cards and singleton component hands
    analysis = {"states": STATES, "cases": {}, "classifications": {}}
    for jid in ("rich",):
        res = raw[jid]["res"]
        for cid in (98567237, 96576187, 97651498):
            analysis["classifications"]["%s_%d" % (jid, cid)] = \
                classify_one(pool, cid, res, inert)
    for cid in DK.COMPONENT_CIDS:
        res = raw["nat_%d" % cid]["res"]
        cl = classify_one(pool, cid, res, inert)
        extra = compare_cases(pool, res, raw["deckonly_%d" % cid]["res"],
                              cid, "nat")
        if extra:
            cl["states"] = sorted(set(cl["states"]) | set(extra))
            cl["reasons"] += list(extra.values())
        cl2 = classify_one(pool, cid, raw["absent_%d" % cid]["res"], inert)
        cl["absent_states"] = cl2["states"]
        analysis["classifications"]["nat_%d" % cid] = cl
    for cid in (98567237, 96576187, 97651498):
        a = raw["rich_remove_%d" % cid]["res"]
        b = raw["rich_deckonly_%d" % cid]["res"]
        cl = classify_one(pool, cid, raw["rich"]["res"], inert)
        extra = compare_cases(pool, raw["rich"]["res"], b, cid, "rich")
        if extra:
            cl["states"] = sorted(set(cl["states"]) | set(extra))
            cl["reasons"] += list(extra.values())
        # duplicate comparison
        d2 = raw["dup2_%d" % cid]["res"]
        base_units = raw["rich"]["res"].get("best_units") or {}
        d_units = d2.get("best_units") or {}
        never = cid in ((d2.get("aggregate") or {}).get(
            "hand_cards_never_used") or [])
        lower = any(int(base_units.get(k, 0)) > int(d_units.get(k, 0))
                    for k in base_units)
        if never or lower:
            cl["states"] = sorted(set(cl["states"]) | {"J"})
            cl["reasons"].append("重复上手第二张未被使用或单位数降低")
        analysis["classifications"]["rich_%d" % cid] = cl
    for cid in DK.COMPONENT_CIDS:
        res = raw["dup2_%d" % cid]["res"]
        cl = classify_one(pool, cid, res, inert)
        never = cid in ((res.get("aggregate") or {}).get(
            "hand_cards_never_used") or [])
        if never:
            cl["states"] = sorted(set(cl["states"]) | {"J"})
            cl["reasons"].append("两张上手至少一张在预算内从未使用")
        analysis["classifications"]["dup2_%d" % cid] = cl
    # replacement deltas
    base = raw["rich"]["res"]
    repl = {}
    for a, b in repl_pairs:
        r = raw["repl_%d_to_%d" % (a, b)]["res"]
        repl["%d_to_%d" % (a, b)] = {
            "base_tags": base.get("quick_tags"),
            "new_tags": r.get("quick_tags"),
            "gained_tags": sorted(set(r.get("quick_tags") or []) -
                                  set(base.get("quick_tags") or [])),
            "lost_tags": sorted(set(base.get("quick_tags") or []) -
                                set(r.get("quick_tags") or [])),
            "base_units": base.get("best_units"),
            "new_units": r.get("best_units"),
            "status": r.get("status")}
    # singleton per-component summaries
    singles = {}
    for cid in DK.COMPONENT_CIDS:
        singles[str(cid)] = {
            "name": DK.name_of(cid),
            "natural_hand": raw["nat_%d" % cid]["res"],
            "deck_not_hand": raw["deckonly_%d" % cid]["res"],
            "absent_deck": raw["absent_%d" % cid]["res"]}
    out = {"budget": {"expansions": args.expansions,
                      "time_limit": args.time_limit},
           "fillers": fillers[:5],
           "analysis": analysis, "singles": singles,
           "replacement": repl, "raw_cases": raw}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"jobs": len(jobs),
                      "classified": len(analysis["classifications"])},
                     ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 废件/重复/卡手状态分类（R25.10.2 P6）", "",
             "- 状态可重叠，A-L 含义：`%s`" % json.dumps(
                 out["analysis"]["states"], ensure_ascii=False),
             "- 预算: `%s`；预算内未找到用途标 L，不直接断言无用。"
             % json.dumps(out["budget"]), ""]
    lines += ["## 分类结果", "",
              "| case | 状态 | 理由 | 事实 |", "|---|---|---|---|"]
    for k, cl in out["analysis"]["classifications"].items():
        lines.append("| %s | %s | %s | %s |" % (
            k, ",".join(cl.get("states") or []) or "-",
            "; ".join(cl.get("reasons") or []),
            json.dumps(cl.get("facts"), ensure_ascii=False)))
    lines += ["", "## 自然上手 vs 卡组保留 vs 不在卡组", "",
              "| 组件 | 上手状态 | 上手标签/单位 | 卡组保留标签/单位 | 不在卡组状态 |",
              "|---|---|---|---|---|"]
    for cid, d in out["singles"].items():
        nat, dk, ab = d["natural_hand"], d["deck_not_hand"], d["absent_deck"]
        lines.append("| %s %s | %s | %s / %s | %s / %s | %s |" % (
            cid, d["name"], nat.get("status"), nat.get("quick_tags"),
            nat.get("best_units"), dk.get("quick_tags"),
            dk.get("best_units"), ab.get("status")))
    lines += ["", "## 实体替换（同手牌大小）", "",
              "| 替换 | 新得标签 | 丢失标签 | 旧单位 | 新单位 |",
              "|---|---|---|---|---|"]
    for k, v in out["replacement"].items():
        lines.append("| %s | %s | %s | %s | %s |" % (
            k, v["gained_tags"], v["lost_tags"],
            json.dumps(v["base_units"], ensure_ascii=False),
            json.dumps(v["new_units"], ensure_ascii=False)))
    lines += ["", "## 注意", "",
              "- 分类只记录预算内可证事实；重复/自然上手结论来自具体"
              "手牌与具体卡组副本数反事实，不外推到任意 40 卡构筑。",
              "- 预算耗尽时只标 L（未找到用途），不标 A（完全无法使用）。",
              ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
