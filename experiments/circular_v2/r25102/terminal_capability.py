"""P8 terminal capability profile + P7 demand summary report."""
import argparse
import json

from experiments.circular_v2.r25102 import capabilities as CAP
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25102 import hand_state as HST
from experiments.circular_v2.r25102 import paths as P

CATEGORIES = {
    "removal": ["removal:destroy", "removal:send_grave", "removal:banish",
                "removal:bounce", "removal:release"],
    "grave_disruption": ["grave:banish", "grave:send", "grave:bounce"],
    "negate": ["negate:effect", "negate:activation",
               "negate:activation_destroy", "negate:activation_banish"],
    "other_interference": ["hand:rip", "lock:continuous",
                           "lock:resource_denial", "lock:restriction"],
    "protection": ["protect:target", "protect:destroy", "protect:effect",
                   "protect:replace"],
    "abilities": ["value:followup", "value:next_turn", "value:recycle",
                  "value:draw", "value:burn", "value:win",
                  "value:battle_lethal"],
}


def state_from_route(route):
    return HST.from_snapshot(
        route.get("final_zones") or {}, hopt=route.get("hopt_used") or {},
        normal_used=bool(route.get("normal_used")),
        locks=route.get("locks") or [],
        deck_used=route.get("deck_used") or {},
        extra_used=route.get("extra_used") or {},
        sp_used=route.get("sp_used") or {},
        equips=route.get("equips") or [],
        xyz_mats=route.get("xyz_mats") or {})


def profile_state(pool, deck, hand, route, opts_base, tag, route_id):
    st = state_from_route(route)
    o = HP.hand_opts(deck, hand, **opts_base)
    prof = CAP.terminal_profile(pool, st, o, include_potential=True)
    static_units, static_tags = {}, {}
    for r in prof.get("effects") or []:
        if r.get("status") == "static":
            for t in r.get("tags") or []:
                static_units[t] = static_units.get(t, 0) + 1
                static_tags.setdefault(t, []).append(
                    {"cid": r["cid"], "name": r["name"],
                     "zone": r["zone"]})
    cats = {}
    for cat, tags in CATEGORIES.items():
        cats[cat] = {
            "tags": [t for t in tags if int(
                (prof.get("legal_units") or {}).get(t, 0)) > 0 or
                int((prof.get("conditional_units") or {}).get(t, 0)) > 0 or
                t in static_units],
            "legal_units": {t: int((prof.get("legal_units") or {}).get(t, 0))
                            for t in tags
                            if int((prof.get("legal_units") or {}).get(t, 0)) > 0},
            "conditional_units": {t: int(
                (prof.get("conditional_units") or {}).get(t, 0))
                for t in tags
                if int((prof.get("conditional_units") or {}).get(t, 0)) > 0},
            "static_tags": {t: static_tags.get(t) for t in tags
                            if t in static_tags}}
    return {
        "tag": tag, "route_id": route_id or route.get("route_id"),
        "hand": [int(c) for c in hand],
        "zones": prof.get("zones"),
        "resources": prof.get("resources"),
        "legal_moves": prof.get("legal_moves"),
        "legal_units": prof.get("legal_units"),
        "conditional_units": prof.get("conditional_units"),
        "static_units": static_units,
        "behavior_units": prof.get("behavior_units"),
        "unit_details": prof.get("unit_details"),
        "competition": prof.get("competition"),
        "field_atk_sum": prof.get("field_atk_sum"),
        "battle_lethal_vs_8000": prof.get("battle_lethal_vs_8000"),
        "categories": cats,
        "effects_tagged": [
            {k: r.get(k) for k in (
                "cid", "name", "eid", "kind", "zone", "timing", "tags",
                "opponent_facing", "target_count", "hopt", "status",
                "requires_opponent_window", "conditional", "unmodeled")}
            for r in prof.get("effects") or [] if r.get("tags")],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--routes-json", default="interrupt_routes.json")
    ap.add_argument("--out", default="terminal_capability.json")
    ap.add_argument("--md", default="TERMINAL_CAPABILITY_REPORT.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    with open(P.OUT / args.routes_json, encoding="utf-8") as f:
        rj = json.load(f)
    deck = dict(rj["deck"])
    deck["fillers"] = rj.get("fillers") or []
    fillers = [int(c) for c in deck.get("fillers") or []]
    out = {"profiles": {}, "demand": None}
    for tag, v in (rj.get("routes") or {}).items():
        route = v.get("verified_route")
        if not route:
            continue
        hand = [int(c) for c in v["hand"]]
        inert = [c for c in hand if c in set(fillers)]
        out["profiles"][tag] = profile_state(
            pool, deck, hand, route,
            {"inert_cids": inert, "inert_mode": "strict"}, tag,
            route.get("route_id"))
    dpath = P.OUT / "demand_realization.json"
    if dpath.exists():
        with open(dpath, encoding="utf-8") as f:
            dj = json.load(f)
        out["demand"] = dj
        hand = [int(c) for c in dj.get("hand") or []]
        inert = [c for c in hand if c in set(fillers)]
        # demand deck differs in extra copies; rebuild from deck1/deck2 not saved
        for tag, key in (("P7_caseA", "case_A_applied_routes"),
                         ("P7_caseB", "case_B_applied_routes")):
            rs = dj.get(key) or []
            if not rs:
                continue
            r = rs[0]
            dk = dict(deck)
            extra = list(deck["extra"])
            if tag == "P7_caseA":
                extra = list(DK.EXTRA_CORE) + list(DK.EXTRA_UNLOCK)
            else:
                extra = list(DK.EXTRA_CORE) + list(DK.EXTRA_UNLOCK) * 2
            dk["extra"] = extra
            inert2 = [c for c in hand if c in set(fillers)]
            out["profiles"][tag] = profile_state(
                pool, dk, hand, r,
                {"inert_cids": inert2, "inert_mode": "strict"}, tag,
                r.get("route_id"))
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"profiles": list(out["profiles"].keys()),
                      "has_demand": bool(out["demand"])},
                     ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 终场能力与需求反推（R25.10.2 P7/P8）", "",
             "## P7 需求反推摘要", ""]
    d = out.get("demand") or {}
    if d:
        dem = d.get("demand_state_no_target_or_material") or {}
        lines += [
            "- 池内满足天国之乱①条件的融合怪兽数: `%s`" %
            dem.get("pool_target_count"),
            "- 当前墓地可用恶魔/天使素材: `%s`" % json.dumps(
                dem.get("grave_fiend_fairy"), ensure_ascii=False),
            "- 当前可直接兑现目标数: `%s`，缺条件目标数: `%s`" % (
                len(dem.get("targets_usable_now") or []),
                dem.get("n_missing")),
            "- 光属性恶魔族素材探针: `%s`" % json.dumps(
                dem.get("light_fiend_probe_for_46640168"),
                ensure_ascii=False),
            ""]
        for k in ("case_A_no_new_components", "case_B_add_extra",
                  "case_C_add_main_and_extra"):
            c = d.get(k) or {}
            lines.append("- %s: status=`%s` goal_met=`%s` n_goal=`%s`" % (
                k, c.get("status"), c.get("goal_met"),
                c.get("n_goal_states")))
            if c.get("candidate"):
                lines.append("  - 新增候选: `%s`" % json.dumps(
                    c["candidate"], ensure_ascii=False))
        for key in ("case_A_applied_routes", "case_B_applied_routes"):
            rs = d.get(key) or []
            if rs:
                r = rs[0]
                lines.append("- %s 实际兑现路线 `%s`：`%s`；终场 `%s`" % (
                    key, r.get("route_id"),
                    [(s.get("op"), s.get("card"), s.get("effect"),
                      s.get("target"), s.get("materials"))
                     for s in r.get("steps") or []],
                    json.dumps(r.get("final_zones"), ensure_ascii=False)))
        ev = d.get("engine_verify") or {}
        lines += ["", "### 真实引擎验证", "```json",
                  json.dumps(ev, ensure_ascii=False)[:4000], "```", ""]
    else:
        lines += ["- 尚未运行 P7 demand_realization。", ""]
    lines += ["## P8 终场能力（多维度，不做人工兑换率）", "",
              "- 单位计数 = 不同 `(标签, HOPT/实体)` 行为数；"
              "`legal_units` 当前可执行，`conditional_units` 条件/窗口待定，"
              "`static_units` 来自场卡文本（需人工核对覆盖对象）。",
              "- 擦 = `negate:effect`；康 = `negate:activation`，"
              "破坏/除外分别为 `negate:activation_destroy` / "
              "`negate:activation_banish`。", ""]
    for tag, p in (out.get("profiles") or {}).items():
        lines += ["### 终场 " + tag, "- 手牌: `%s`；路线: `%s`；场攻: `%s`；"
                  "8000+一击线: `%s`" % (
                      p.get("hand"), p.get("route_id"),
                      p.get("field_atk_sum"), p.get("battle_lethal_vs_8000")),
                  "- 区域: `%s`" % json.dumps(p.get("zones"),
                                            ensure_ascii=False),
                  "- 资源账本: `%s`" % json.dumps(p.get("resources"),
                                                ensure_ascii=False),
                  ""]
        lines += ["| 类别 | 当前可执行 units | 条件 units | 静态文本 tags |",
                  "|---|---|---|---|"]
        for cat, c in (p.get("categories") or {}).items():
            lines.append("| %s | %s | %s | %s |" % (
                cat, json.dumps(c.get("legal_units"), ensure_ascii=False),
                json.dumps(c.get("conditional_units"), ensure_ascii=False),
                json.dumps(list((c.get("static_tags") or {}).keys()),
                           ensure_ascii=False)))
        bu = p.get("behavior_units") or {}
        lines += ["", "- 独立行为计数(按 HOPT/实体 key 合并): legal_now=`%s` "
                  "conditional=`%s` static=`%s` total=`%s`" % (
                      bu.get("legal_now"), bu.get("conditional"),
                      bu.get("static"), bu.get("total")),
                  "- 共享次数/多标签行为组: `%s`" % json.dumps(
                      bu.get("shared_key_groups"), ensure_ascii=False),
                  "- 资源竞争/共享使用: `%s`" % json.dumps(
                      p.get("competition"), ensure_ascii=False), ""]
        for t, det in (p.get("unit_details") or {}).items():
            lines.append("- `%s`: `%s`" % (t, json.dumps(
                det, ensure_ascii=False)[:700]))
        lines.append("")
    lines += ["## 说明与限制", "",
              "- 能力不压成单一分数，不定义跨类别交换率；不同终场按上述"
              "多维向量和具体卡名/时机并列比较。",
              "- `conditional_units` 包含需要对方动作/窗口或未满足条件的"
              "潜在效果，不等同于当前可执行。",
              "- 真实引擎验证的是路线落点区域一致；引擎不直接输出文本能力"
              "分类，能力标签来自动作与文本规则。", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
