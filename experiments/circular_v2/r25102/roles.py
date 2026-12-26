"""P10 dynamic card roles from concrete solver/route/experiment evidence."""
import argparse
import json
from collections import defaultdict

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import paths as P


def _load(name):
    p = P.OUT / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _tags(caps):
    out = set()
    for c in caps or ():
        s = str(c)
        if s.startswith("tag:") and len(s.split(":")) >= 3:
            p = s.split(":")
            out.add(p[1] + ":" + p[2])
    return sorted(out)


def _add(ev, cid, key, item):
    arr = ev[int(cid)][key]
    if item not in arr:
        arr.append(item)


def _from_routes(ev, routes, source):
    for rt in routes or []:
        steps = rt.get("steps") or []
        for i, s in enumerate(steps):
            op = s.get("op")
            card = s.get("card")
            if card is not None and op in ("activate", "trigger",
                                           "normal_summon"):
                _add(ev, card, "self_actions", {"source": source,
                                                "op": op,
                                                "effect": s.get("effect"),
                                                "first": i == 0})
            for k in ("search", "discard", "materials", "targets"):
                for c in s.get(k) or ():
                    if c is not None and int(c) != int(card or -1):
                        _add(ev, c, "used_by_other", {
                            "source": source, "role": k,
                            "card": card, "effect": s.get("effect")})
            for c in s.get("costs") or ():
                cid = c.get("cid") if isinstance(c, dict) else c
                if cid is not None:
                    _add(ev, cid, "hand_cost", {
                        "source": source,
                        "kind": c.get("kind") if isinstance(c, dict) else ""})
        fz = rt.get("final_zones") or {}
        for z in ("hand", "field", "grave", "szone", "banished"):
            for cid in (fz.get(z) or {}):
                _add(ev, int(cid), "terminal_zone", {"source": source,
                                                     "zone": z})
        units = rt.get("units") or {}
        for t in ("protect:target", "protect:destroy", "protect:effect",
                  "protect:replace"):
            if int(units.get(t, 0) or 0) > 0:
                for cid in (fz.get("field") or {}):
                    _add(ev, int(cid), "protection_terminal",
                         {"source": source, "tag": t})
        if int(units.get("value:next_turn", 0) or 0) > 0 or \
                int(units.get("value:recycle", 0) or 0) > 0:
            for z in ("hand", "grave", "field"):
                for cid in (fz.get(z) or {}):
                    _add(ev, int(cid), "sustain_terminal",
                         {"source": source, "zone": z})


def _from_actions(ev, pool, cid):
    for a in pool.actions(int(cid)):
        if not a.get("moves") and not a.get("fusion"):
            continue
        from experiments.circular_v2.r25102 import capabilities as CAP
        tags = CAP.classify_action(pool, int(cid), a)
        for t in tags:
            if t.startswith(("negate:", "removal:", "grave:", "protect:",
                             "lock:", "hand:")):
                _add(ev, cid, "action_caps", {"eid": a.get("eid"),
                                              "kind": a.get("kind"),
                                              "tags": sorted(tags)})
        if a.get("kind") in ("quick", "trigger_quick"):
            _add(ev, cid, "quick_actions", a.get("eid"))


def _labels(ev, cid):
    r = ev[int(cid)]
    out = []
    if r["self_actions"]:
        if any(x.get("first") for x in r["self_actions"]):
            out.append("one_card_or_first_action_candidate")
        out.append("self_effect_participant")
    if any(x["role"] in ("search", "materials", "targets")
           for x in r["used_by_other"]):
        out.append("deck_required_target_or_material")
    if r["hand_cost"] or any(x["role"] == "discard"
                             for x in r["used_by_other"]):
        out.append("hand_cost_or_fodder")
    if any(x["role"] == "materials" for x in r["used_by_other"]):
        out.append("material")
    if any(x.get("op") == "normal_summon" for x in r["self_actions"]):
        out.append("normal_summon_used")
    if r["protection_terminal"] or any(
            any(t.startswith("protect:") for t in x.get("tags", []))
            for x in r["action_caps"]):
        out.append("protection_capability")
    if r["sustain_terminal"]:
        out.append("sustain_or_next_turn_resource")
    if r["quick_actions"] or any(
            any(t.startswith(("negate:", "removal:", "grave:"))
                for t in x.get("tags", [])) for x in r["action_caps"]):
        out.append("interference_capability")
    if any(x.get("zone") in ("field", "grave", "szone", "hand")
           for x in r["terminal_zone"]):
        out.append("terminal_presence")
    if r["never_used_in_hand"]:
        out.append("conditional_brick_under_budget")
    if r["interruption_new_use"]:
        out.append("post_interruption_alternative")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="roles.json")
    ap.add_argument("--md", default="ROLES_REPORT.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    ev = defaultdict(lambda: defaultdict(list))
    routes_doc = _load("interrupt_routes.json")
    ver_routes = []
    if routes_doc:
        for v in (routes_doc.get("routes") or {}).values():
            if v.get("verified_route"):
                ver_routes.append(v["verified_route"])
    _from_routes(ev, ver_routes, "verified_routes")
    p3 = _load("route_compare.json")
    if p3:
        for hname, cfg in (p3.get("results") or {}).items():
            for cname, r in (cfg or {}).items():
                if isinstance(r, dict):
                    _from_routes(ev, r.get("routes") or [],
                                 "P3:%s:%s" % (hname, cname))
    p4 = _load("target_in_hand.json")
    if p4:
        cases = p4.get("cases") or []
        if isinstance(cases, dict):
            cases = [{"tag": k, **v} for k, v in cases.items()]
        for c in cases:
            if isinstance(c, dict):
                _from_routes(ev, c.get("routes") or [],
                             "P4:" + str(c.get("tag")))
    p6 = _load("brick_duplicate.json")
    if p6:
        for cid, d in (p6.get("singles") or {}).items():
            for cond in ("natural_hand",):
                r = d.get(cond) or {}
                if cid in [str(x) for x in
                           (r.get("aggregate") or {}).get(
                               "hand_cards_never_used") or []]:
                    _add(ev, int(cid), "never_used_in_hand",
                         {"source": "P6:" + cond,
                          "status": r.get("status")})
    p9 = _load("interference.json")
    if p9:
        for htag, h in (p9.get("hands") or {}).items():
            for a in h.get("activations") or []:
                _from_routes(ev, ((a.get("free_replan") or {}).get(
                    "routes") or []),
                             "P9:%s:%s" % (htag, a.get("trap")))
                for cid in a.get("new_uses_after") or []:
                    _add(ev, int(cid), "interruption_new_use",
                         {"source": "P9:%s:%s" % (htag, a.get("trap")),
                          "window": a.get("activate_index")})
    cids = sorted(set(ev.keys()) | set(DK.COMPONENT_CIDS) |
                  set(DK.EXTRA_CORE) | set(DK.EXTRA_UNLOCK))
    for cid in cids:
        _from_actions(ev, pool, cid)
    rows = {}
    for cid in cids:
        if not ev.get(cid) and cid not in DK.COMPONENT_CIDS:
            continue
        ev[cid].setdefault("never_used_in_hand", [])
        ev[cid].setdefault("interruption_new_use", [])
        rows[str(int(cid))] = {
            "cid": int(cid), "name": DK.name_of(int(cid)),
            "roles": _labels(ev, cid), "evidence": {
                k: v[:8] for k, v in ev[cid].items()}}
    out = {"cards": rows,
           "note": "标签由具体手牌/路线/干扰结果推出；不作强度排序；"
                   "conditional_brick 仅表示预算内该上手样本未使用。"}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"cards": len(rows)}, ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 动态卡片角色报告（R25.10.2 P10）", "",
             "- 不排序、不打分；每行列出预算内可验证事实与角色标签。",
             "- `%s`" % out.get("note"), "",
             "| 卡 | 角色标签 | 事实摘要 |", "|---|---|---|"]
    for cid, r in out["cards"].items():
        ev = r["evidence"]
        summary = {
            "self_actions": len(ev.get("self_actions") or []),
            "used_by_other": len(ev.get("used_by_other") or []),
            "hand_cost": len(ev.get("hand_cost") or []),
            "terminal_zone": len(ev.get("terminal_zone") or []),
            "protection_terminal": len(ev.get("protection_terminal") or []),
            "sustain_terminal": len(ev.get("sustain_terminal") or []),
            "quick_actions": ev.get("quick_actions"),
            "interruption_new_use": ev.get("interruption_new_use"),
            "never_used_in_hand": ev.get("never_used_in_hand")}
        lines.append("| %s %s | %s | `%s` |" % (
            cid, r["name"], ",".join(r["roles"]) or "-",
            json.dumps(summary, ensure_ascii=False)))
    lines += ["", "## 原始证据位置", "",
              "- 每条 evidence 带 source（verified_routes / P3 / P4 / P9 / "
              "P6）和具体 role/zone/window；详见 `roles.json`。", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
