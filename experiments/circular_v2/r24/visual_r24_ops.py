"""Analysis operations behind the R24 hand-analysis visual server."""
import copy
import random

from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import decks as DK, patches

from . import capability_set as CS
from . import conflicts as CF
from . import explain_zh as EZ
from . import model as MD
from . import paths
from . import semantic_status as SS
from . import solver as SV
from . import usage as US


def parse_text(text):
    zones = {"main": [], "extra": [], "side": []}
    cur = zones["main"]
    for line in text.splitlines():
        s = line.strip()
        if s in ("#main", "#extra", "!side"):
            cur = zones[s.lstrip("#!")]
        elif s and not s.startswith(("#", "!")):
            try:
                cur.append(int(s))
            except ValueError:
                pass
    return {"name": "uploaded", "path": "uploaded", **zones}


def load(body):
    if body.get("ydk_text"):
        return parse_text(body["ydk_text"])
    return DK.load_deck(body["deck"])


def _engine_rows(cids):
    d = paths.read_json(paths.OUT / "engine_validation_r24.json") or {}
    return [{"label": p.get("label"), "card": p.get("card"),
             "level": p["levels"]["level"],
             "v5_hits": p["levels"].get("v5_hits"),
             "divergence": p.get("divergence"),
             "v0_plan": p["levels"].get("V0_plan")}
            for p in d.get("probes") or () if p.get("card") in cids]


def summary(res, st):
    recs = [r for r in res.get("records") or ()
            if not r.get("path_stochastic")]
    best = SV.best_record(res)
    field = [x for x in best["state"].mzone + best["state"].emz
             if not x.get("token") and x["cid"] > 0] if best else []
    return {"effective": any(r["capability"]["effective"] for r in recs),
            "cap_count": max((r["capability"]["cap_count"] for r in recs),
                             default=0),
            "terminal": bool(best and best["capability"]["terminal"]),
            "field_count": len(field),
            "field_names": [EZ.name_of(x["cid"]) for x in field],
            "remaining_names": [EZ.name_of(x["cid"]) for x in best["state"]
                                .hand] if best else [],
            "nodes": res.get("nodes"), "truncated": res.get("truncated")}


def analyze(deck, hand, opp_window=False, depth=3, budget=100):
    hand = [int(x) for x in hand]
    opts = None
    if opp_window and deck.get("main"):
        opts = {"opp_field": [int(deck["main"][0])]}
    st = MD.build_state(deck, hand, opts)
    sv = SV.Solver(choice_cap=2)
    res = sv.dfs(st, depth=depth, budget=budget)
    recs = [r for r in res.get("records") or ()
            if r.get("trace") and not r.get("path_stochastic")]
    best_act = max(recs, key=lambda r: (r["capability"]["cap_count"],
                                        -r["depth"])) if recs else None
    best_steps = EZ.steps_zh(best_act["trace"]) if best_act else []
    outs = CS.capability_set(res, st)
    summ = summary(res, st)
    conf = CF.analyze(st, solver=sv)
    usage = list(US.analyze_usage(res, st, max_records=6)["entities"]
                 .values())
    names = [EZ.name_of(c) for c in hand]
    counts = {}
    for c in hand:
        counts[c] = counts.get(c, 0) + 1
    dup = ["%s×%d" % (EZ.name_of(c), n) for c, n in counts.items() if n > 1]
    sem = {}
    for c in set(hand):
        s = SS.card_semantic_status(c)
        sem[str(c)] = {"name": s["name"], "status": s["status"],
                       "effects_total": s["effects_total"],
                       "effects_partial": s["effects_partial"]}
    unknown = []
    for s in sem.values():
        if s["status"] != "ok":
            unknown.append("%s 语义状态=%s" % (s["name"], s["status"]))
    trunc = res.get("truncated") or {}
    if trunc.get("budget"):
        unknown.append("搜索预算耗尽，未找到不等于不存在")
    if trunc.get("depth"):
        unknown.append("搜索深度耗尽（depth=%d）" % depth)
    initial = [{"type": a.get("type"), "cid": a.get("cid"),
                "name": EZ.name_of(a.get("cid")),
                "eid": (a.get("eff") or {}).get("eid") or a.get("eid")}
               for a in AC.enumerate_actions(st)]
    payload = {
        "deck": deck.get("name"), "hand": hand, "hand_names": names,
        "duplicate_note": ("重复实体：" + "、".join(dup)) if dup else None,
        "initial_actions": initial,
        "best_steps": best_steps,
        "outcome_summary": ("可执行=%s，能力数=%s，干扰=%s，场面怪兽=%s，"
                            "结果数=%d" % (
                                summ["effective"], summ["cap_count"],
                                summ["terminal"], summ["field_count"],
                                len(outs))),
        "summary": summ,
        "outcomes_top": [{"depth": o["depth"], "cap_count": o["cap_count"],
                          "field": [f["name"] for f in o["field"]],
                          "remaining_hand": [h["name"] for h in
                                             o["remaining_hand"]],
                          "retained_handtraps": o["retained_handtrap_count"],
                          "status": o["status"]} for o in
                         sorted(outs, key=lambda x: (-x["cap_count"],
                                                      x["depth"]))[:5]],
        "conflicts": [{"type": c["type"],
                       "contested_resource": c["contested_resource"],
                       "avoidable_by_reorder": c["avoidable_by_reorder"],
                       "alternative_action": c["alternative_action"],
                       "genuine_incompatibility":
                       c["genuine_incompatibility"]}
                      for c in conf["conflicts"]],
        "usage": usage, "semantic": sem,
        "engine_evidence": _engine_rows(set(hand)), "unknown": unknown}
    payload["zh"] = EZ.hand_answer_zh(payload)
    return payload


def _quick(deck, hand, disabled=None, opp_window=False, depth=2, budget=60):
    patches.install()
    prev = None
    if disabled:
        cid, eid = int(disabled[0]), disabled[1]
        prev = patches._VIRTUAL_SEMANTICS.get(cid)
        cs = copy.deepcopy(patches._semantics(cid))
        want = str(eid).lstrip("e")
        for e in cs.get("effects") or ():
            if str(e.get("eid") or "").lstrip("e") == want:
                e["supplies"] = []
                e["locks"] = []
                e["trigger_like"] = False
        patches._VIRTUAL_SEMANTICS[cid] = cs
    try:
        opts = {"opp_field": [int(deck["main"][0])]} if (
            opp_window and deck.get("main")) else None
        st = MD.build_state(deck, hand, opts)
        res = SV.Solver(choice_cap=1).dfs(st, depth=depth, budget=budget)
        return summary(res, st)
    finally:
        if disabled:
            if prev is None:
                patches._VIRTUAL_SEMANTICS.pop(int(disabled[0]), None)
            else:
                patches._VIRTUAL_SEMANTICS[int(disabled[0])] = prev


def disable_effect(deck, hand, cid, eid):
    a = _quick(deck, hand)
    b = _quick(deck, hand, disabled=(cid, eid))
    return {"before": a, "after": b,
            "zh": EZ.diff_answer_zh("原状态", a, "禁用 %s %s" % (
                EZ.name_of(cid), eid), b)}


def replace_card(deck, hand, index, new_cid):
    hand = [int(x) for x in hand]
    new_hand = list(hand)
    new_hand[int(index)] = int(new_cid)
    a = _quick(deck, hand)
    b = _quick(deck, new_hand)
    out = {"old_hand": hand, "new_hand": new_hand,
           "before": a, "after": b,
           "zh": EZ.diff_answer_zh("原手牌", a, "替换第%d张后" % (
               int(index) + 1), b)}
    try:
        out["analysis"] = analyze(deck, new_hand)
    except Exception as exc:
        out["analysis_error"] = str(exc)
    return out


def random_hand(deck, seed):
    rng = random.Random(int(seed))
    main = [int(x) for x in deck.get("main") or ()]
    if len(main) < 5:
        raise ValueError("deck too small")
    return {"hand": rng.sample(main, 5), "seed": int(seed)}
