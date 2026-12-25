"""Chinese per-card deck rationale generated from structured evidence."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r253 import tactic as T

from . import constraints as K, deckspace as DS, search as SR
from .explain_text import KEYS, _delta, _delta_zh, _purpose, _sig


def explain_deck(main_c, extra_c, tactics, sem, results, pool, rules,
                 groups=None, theme_codes=None, counterfactual=True):
    main_c = Counter({int(k): int(v) for k, v in main_c.items() if int(v) > 0})
    extra_c = Counter({int(k): int(v) for k, v in extra_c.items() if int(v) > 0})
    per = {x["id"]: x for x in results.get("per_tactic") or []}
    active = [t for t in tactics if t.get("engine_verified", True)]
    base = SR.metric_vec(results)
    base_rec = {"main": dict(main_c), "extra": dict(extra_c),
                "vec": base, "result": results}
    s = None
    if counterfactual:
        s = SR.Search(pool, tactics, sem, rules, groups=groups, deep=True,
                      max_evals=500)
        s.cache[K.canonical_key(main_c, extra_c)] = base_rec
        s.evaluated.append(base_rec)
    ranking, part = DS.priority_pool(tactics, pool, sem)
    mains, extras = set(DS.main_cids(pool)), set(DS.extra_cids(pool))
    by_sig = {}
    for c in mains:
        by_sig.setdefault(_sig(c, active), []).append(c)
    main_rows = []
    for cid, n in sorted(main_c.items()):
        roles = []
        for t in active:
            pr = (per.get(t.get("id")) or {}).get("prob_covered", 0.0)
            for z in ("H", "D"):
                for sl in t.get(z) or ():
                    if T.slot_matches(sl, cid):
                        roles.append({
                            "id": t.get("id"), "zone": z, "k": sl.get("k"),
                            "role": sl.get("role"), "startup": t.get("category")
                            in ("one_card", "pseudo_one", "two_card",
                                "three_card", "multi_card") and
                            any(x in (t.get("tags") or ()) for x in
                                ("search", "xyz_summon", "revive",
                                 "summon_deck", "destroy", "draw",
                                 "set_szone",
                                 "negate", "removal", "granted_negate")),
                            "prob": pr, "category": t.get("category"),
                            "tags": t.get("tags") or [],
                            "level": t.get("engine_level"),
                        })
        fl = sem.get(cid) or {}
        alts = [c for c in by_sig.get(_sig(cid, active), [])
                if c != cid and c in mains][:4]
        if fl.get("hand_trap"):
            ht_alts = [c for c in mains if c != cid and
                       (sem.get(c) or {}).get("hand_trap")][:4]
            alts = list(dict.fromkeys(alts + ht_alts))[:4]
        cf_rem = cf_add = None
        if s is not None:
            m2 = Counter(main_c)
            m2[cid] -= 1
            if m2[cid] <= 0:
                del m2[cid]
            rep = next((c for c in reversed(ranking)
                        if c != cid and m2.get(c, 0) < DS.cap_for(rules, c)),
                       None)
            if rep is not None:
                m2[rep] += 1
                rec2 = s.evaluate(m2, extra_c)
                if rec2 is not None:
                    cf_rem = {"removed": cid, "replacement": rep,
                              "replacement_name": C.name(rep),
                              "delta": _delta(base, rec2["vec"])}
            if main_c[cid] < DS.cap_for(rules, cid):
                don = next((c for c in reversed(ranking)
                            if c != cid and main_c.get(c, 0) > 0), None)
                if don is not None:
                    m3 = Counter(main_c)
                    m3[don] -= 1
                    if m3[don] <= 0:
                        del m3[don]
                    m3[cid] += 1
                    rec3 = s.evaluate(m3, extra_c)
                    if rec3 is not None:
                        cf_add = {"removed": don,
                                  "removed_name": C.name(don),
                                  "added": cid,
                                  "delta": _delta(base, rec3["vec"])}
        evidence = ("T5真实引擎验证（%d条路线可行）" %
                    sum(1 for r in roles if r["prob"] > 0))
        if not any(r["prob"] > 0 for r in roles):
            evidence = "无已验证路线使用；仅静态语义/填充"
        row = {
            "cid": cid, "name": C.name(cid), "count": n,
            "purpose": _purpose(cid, roles, sem, theme_codes),
            "roles": roles, "starter": any(r["startup"] and r["zone"] == "H"
                                            and r["k"] == "named"
                                            and r["prob"] > 0 for r in roles),
            "deck_target": any(r["zone"] == "D" and r["prob"] > 0
                               for r in roles),
            "identity_synergy": bool(theme_codes and
                                     set(C.setcodes(cid)) & set(theme_codes)),
            "alternatives": [{"cid": c, "name": C.name(c)} for c in alts],
            "removal_counterfactual": cf_rem,
            "addition_counterfactual": cf_add,
            "same_name_note": ("同名卡投入%d张；多张同名卡会占用多个卡位，"
                               "效果一回合一次时同名追加不能重复触发" % n)
            if n > 1 else "同名卡仅投入1张",
            "evidence_level": evidence,
        }
        row["zh"] = ("%s（ID %d）×%d：%s。参与战术：%s。启动点=%s，卡组目标=%s，"
                     "本家关联=%s。替代：%s。移除1张：%s；加入1张：%s。%s。证据：%s"
                     % (row["name"], cid, n, row["purpose"],
                        ",".join(sorted({r["id"] for r in roles if r["prob"] > 0})) or "无",
                        "是" if row["starter"] else "否",
                        "是" if row["deck_target"] else "否",
                        "是" if row["identity_synergy"] else "否",
                        ",".join(a["name"] for a in row["alternatives"]) or "无",
                        _delta_zh(cf_rem["delta"]) if cf_rem else "未计算",
                        _delta_zh(cf_add["delta"]) if cf_add else "不可加入/未计算",
                        row["same_name_note"], row["evidence_level"]))
        main_rows.append(row)
    extra_rows = []
    for cid, n in sorted(extra_c.items()):
        roles = []
        for t in active:
            pr = (per.get(t.get("id")) or {}).get("prob_covered", 0.0)
            for sl in t.get("E") or ():
                if T.slot_matches(sl, cid):
                    roles.append({"id": t.get("id"), "zone": "E",
                                  "k": sl.get("k"), "prob": pr,
                                  "tags": t.get("tags") or [],
                                  "category": t.get("category"),
                                  "level": t.get("engine_level")})
        alts = [c for c in extras if c != cid and c not in extra_c][:4]
        cf_rem = cf_add = None
        if s is not None:
            e2 = Counter(extra_c)
            e2[cid] -= 1
            if e2[cid] <= 0:
                del e2[cid]
            rec2 = s.evaluate(main_c, e2)
            if rec2 is not None:
                cf_rem = {"removed": cid, "delta": _delta(base, rec2["vec"])}
            if sum(extra_c.values()) < int(rules.get("extra_max", 15)):
                e3 = Counter(extra_c)
                e3[cid] += 1
                rec3 = s.evaluate(main_c, e3)
                if rec3 is not None:
                    cf_add = {"added": cid, "delta": _delta(base, rec3["vec"])}
        reach = max((r["prob"] for r in roles), default=0.0)
        evidence = ("T5真实引擎验证（被%d条战术需要，最高可达概率%.3f）"
                    % (len(roles), reach)) if roles else "无已验证战术需要此额外怪兽"
        row = {
            "cid": cid, "name": C.name(cid), "count": n,
            "purpose": ("额外卡组终端/中转：参与 %d 条已验证额外召唤路线" %
                        len(roles)) if roles else
            "无已验证路线使用；不应为凑数而填入额外卡组",
            "roles": roles, "starter": False,
            "deck_target": bool(roles),
            "identity_synergy": bool(theme_codes and
                                     set(C.setcodes(cid)) & set(theme_codes)),
            "alternatives": [{"cid": c, "name": C.name(c)} for c in alts],
            "removal_counterfactual": cf_rem,
            "addition_counterfactual": cf_add,
            "same_name_note": ("同名额外怪兽投入%d张" % n) if n > 1
            else "同名额外怪兽仅投入1张",
            "evidence_level": evidence,
        }
        row["zh"] = ("%s（ID %d）×%d：%s。参与战术：%s。本家关联=%s。替代：%s。"
                     "移除1张：%s；加入1张：%s。%s。证据：%s"
                     % (row["name"], cid, n, row["purpose"],
                        ",".join(sorted({r["id"] for r in roles if r["prob"] > 0})) or "无",
                        "是" if row["identity_synergy"] else "否",
                        ",".join(a["name"] for a in row["alternatives"]) or "无",
                        _delta_zh(cf_rem["delta"]) if cf_rem else "未计算",
                        _delta_zh(cf_add["delta"]) if cf_add else "不可加入/未计算",
                        row["same_name_note"], row["evidence_level"]))
        extra_rows.append(row)
    return {"main": main_rows, "extra": extra_rows,
            "n_main_unexplained": sum(1 for r in main_rows if not r["roles"]),
            "n_extra_unexplained": sum(1 for r in extra_rows if not r["roles"])}
