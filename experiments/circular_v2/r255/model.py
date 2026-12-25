"""Unified tactic representation T=(H,D,E,A,O,L,X) and evidence levels."""

LEVELS = [
    ("T0", "身份相似"),
    ("T1", "明确资源供需"),
    ("T2", "联合资源可满足"),
    ("T3", "完整抽象计划"),
    ("T4", "真实引擎连续执行"),
    ("T5", "真实引擎预期收益"),
    ("T6", "反事实确认配合"),
]
LEVEL_RANK = {k: i for i, (k, _) in enumerate(LEVELS)}

STATUS = {
    "candidate": "未编译候选",
    "semantic_unsupported": "语义不支持",
    "resource_unsatisfied": "已知资源不足",
    "plan": "已生成抽象计划",
    "budget_exhausted": "搜索预算耗尽",
    "not_attempted": "尚未尝试",
    "engine_attempted": "已进入引擎验证",
    "engine_executed": "引擎完整执行",
    "engine_verified": "引擎确认预期收益",
    "engine_failed": "引擎验证失败",
    "counterfactual_confirmed": "反事实确认配合",
    "model_infeasible": "模型不可行",
    "witness_missing": "缺少起手见证",
}


def component(cid, role, zone="", when="", consumed=False, payoff=False,
              alternatives=(), tasks=()):
    return {
        "cid": int(cid), "role": role, "zone": zone, "when": when,
        "consumed": bool(consumed), "provides_payoff": bool(payoff),
        "alternatives": [int(x) for x in alternatives],
        "tasks": list(tasks),
    }


def tactic_record(tid, cards, h, d, e, steps, outputs, external=(), locks=(),
                  components=(), level="T3", status="plan", engine=None,
                  counterfactual=None, meta=None):
    cards = sorted(set(int(c) for c in cards))
    return {
        "schema": "r255_tactic_v1", "id": tid, "cards": cards,
        "H": list(h or ()), "D": list(d or ()), "E": list(e or ()),
        "A": {"steps": list(steps or ())},
        "O": {"outputs": list(outputs or ())},
        "L": {"locks": list(locks or ()), "limits": []},
        "X": list(external or ()),
        "components": list(components or ()),
        "level": level, "status": status,
        "engine": engine, "counterfactual": counterfactual,
        "meta": meta or {},
    }


def requirement_slot(slot, cid=None, filt=None, count=1, zone="HAND",
                     role=""):
    rec = {"slot": slot, "count": int(count), "zone": zone, "role": role}
    if cid is not None:
        rec["k"] = "named"
        rec["cid"] = int(cid)
    else:
        rec["k"] = "filter"
        rec["filter"] = dict(filt or {})
    return rec


def promote_level(tactic, level):
    if LEVEL_RANK.get(level, 0) > LEVEL_RANK.get(tactic.get("level"), 0):
        tactic["level"] = level
        tactic["status"] = STATUS.get(_status_for_level(level), tactic["status"])


def _status_for_level(level):
    return {"T4": "engine_executed", "T5": "engine_verified",
            "T6": "counterfactual_confirmed"}.get(level, "plan")


def level_of_status(status):
    return {"plan": "T3", "engine_attempted": "T3",
            "engine_executed": "T4", "engine_verified": "T5",
            "counterfactual_confirmed": "T6"}.get(status, "T1")
