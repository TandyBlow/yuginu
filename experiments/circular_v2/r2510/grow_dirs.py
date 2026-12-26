"""Iterative package growth (directions A-J) with re-solve per round."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import deck_build as DB, engine_verify as EV, forward as FW, paths as P, search as S


def starter_candidates(pool, target, limit=20):
    out = []
    tgt = int(target)
    for cid in pool.main:
        if cid == tgt:
            continue
        for a in pool.actions(cid):
            for mv in a.get("moves") or ():
                if mv.get("op") in ("search", "to_hand") and \
                        "DECK" in (mv.get("from") or []) and \
                        pool.matches(tgt, mv.get("filter") or {}):
                    out.append({"cid": cid, "name": C.name(cid),
                                "effect": a.get("effect"),
                                "zones": a.get("zones")})
                    break
            if out and out[-1]["cid"] == cid:
                break
    seen, uniq = set(), []
    for x in out:
        if x["cid"] in seen:
            continue
        seen.add(x["cid"])
        uniq.append(x)
    return uniq[:limit]


def _components(routes):
    cards = Counter()
    for r in routes:
        for cid in set(int(x) for x in (r.get("deck_req") or {})) | \
                set(int(x) for x in (r.get("extra_req") or {})):
            cards[cid] += 1
        cards[int(r["target"])] += 1
    return cards


def _route_sig(r):
    return (r["route_id"], r.get("route_sig") or
            tuple((s.get("op"), s.get("card"), s.get("target"))
                  for s in r.get("steps") or ()))


def undominated_plans(plans):
    rows = []
    for p in plans:
        vec = (p.get("opening_coverage_primary_route", 0.0),
               len(p.get("extra_counts") or {}),
               -p.get("filler_cards", 0),
               -len(p.get("main_counts") or {}))
        rows.append((p["plan"], vec))
    keep = []
    for i, (nm, v) in enumerate(rows):
        dom = any(j != i and all(a >= b for a, b in zip(w, v)) and
                  any(a > b for a, b in zip(w, v))
                  for j, (_, w) in enumerate(rows))
        if not dom:
            keep.append({"plan": nm, "vector": list(v)})
    return keep


def propose_directions(pool, target, verified, plans, interference=None,
                       providers=None):
    comp = _components(verified)
    starters = starter_candidates(pool, target)
    gy_use = Counter()
    for r in verified:
        for s in r.get("steps") or ():
            if s.get("op") in ("activate", "trigger") and \
                    any(z in ("GRAVE", "REMOVED")
                        for z in (s.get("source_zones") or ())):
                gy_use[s.get("card")] += 1
    out = [
        {"dir": "A", "name": "新动点",
         "candidates": starters,
         "evidence": "全池扫描可检索目标 %s 的卡 %d 张" % (
             C.name(int(target)), len(starters))},
        {"dir": "B", "name": "补强动点",
         "candidates": [{"cid": c, "name": C.name(c), "routes": n}
                        for c, n in comp.most_common(10)],
         "evidence": "已证路线共享组件前10"},
        {"dir": "C", "name": "减少卡手",
         "evidence": "按覆盖率阈值调整目标/类别副本数，见方案覆盖率"},
        {"dir": "D", "name": "回收死抽",
         "candidates": [{"cid": c, "name": C.name(c), "uses": n}
                        for c, n in gy_use.items()],
         "evidence": "墓地/除外区发动并被路线使用的卡"},
        {"dir": "E", "name": "提高上限",
         "evidence": "额外卡组已证目标：%s" % ", ".join(
             C.name(int(c)) for c in (verified[0].get("extra_req") or {}))},
        {"dir": "F", "name": "抗一次干扰",
         "evidence": "干扰实验见 interference 结果；替代起手组件"
                     "可由干扰实验提供"},
        {"dir": "G", "name": "组件复用",
         "evidence": "同一卡在多条已证路线中复用次数：%d 种" % len(comp)},
        {"dir": "H", "name": "跨主题接入",
         "evidence": "跨 setcode 组件：%s" % ", ".join(
             C.name(c) for c in comp
             if not (set(C.setcodes(c)) & set(C.setcodes(int(target)))))},
        {"dir": "I", "name": "替代路线",
         "evidence": "已证替代路线 %d 条" % len(verified)},
        {"dir": "J", "name": "反向利用代价/负面",
         "evidence": "代价返回/解放/丢弃后产生新可用能力的步骤数：%d" %
                     sum(1 for r in verified for s in (r.get("steps") or ())
                         if s.get("costs"))},
    ]
    if interference:
        for row in (interference.get("resilience") or ()):
            if row.get("resilience_gain"):
                out[5]["candidates"] = [{
                    "cid": row.get("backup_cid"),
                    "name": row.get("backup_name"),
                    "gain": "灰流丽无效目标后仍完成路线"}]
                out[5]["evidence"] += "；已证替代入口 %s" % row.get(
                    "backup_name")
    return out
