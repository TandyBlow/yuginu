"""Structured records and generic output vocabulary for R25.4 (no weights)."""

OUTPUT_ZH = {
    "starter": "独立启动", "field_body": "场上怪兽身板", "extender": "补点/延伸",
    "search": "确定性检索", "special_summon": "特殊召唤", "deck_summon": "卡组特召",
    "grave_setup": "堆墓/送墓", "grave_resource": "墓地资源", "revive": "复活",
    "recycle": "回收/回手", "draw": "抽卡(随机)", "removal": "去除",
    "negate": "无效/干扰", "hand_rip": "手牌干扰", "lock": "封锁",
    "protection": "保护", "burn": "伤害", "attribute_key": "属性资源",
    "level_key": "等级/阶级资源", "material": "额外召唤素材",
    "normal_keep": "保留通召权", "extra_summon": "额外卡组召唤",
    "set_quick": "盖放/速攻", "entry": "系统入口", "utility": "辅助",
    "extra_normal": "追加通召", "special_win": "特殊胜利",
}

REL_ZH = {
    "search": "检索", "special_summon_deck": "卡组特召",
    "special_summon_extra": "额外卡组特召", "special_summon_grave": "墓地特召",
    "revive": "复活", "send_to_grave": "卡组送墓", "recycle": "回收",
    "reveal_condition": "展示条件", "pay_cost": "支付代价",
    "demand_identity": "身份需求", "field_condition": "场上条件",
    "material_of_extra": "额外召唤素材", "grant": "赋予效果",
    "protect": "保护", "trigger": "触发", "resource_convert": "可转换资源",
    "entry": "其他系统入口", "shared_grave": "共享墓地",
    "shared_deck_target": "共享卡组目标", "shared_extra_target": "共享额外目标",
    "lock_conflict": "自肃冲突", "normal_competition": "通召竞争",
    "hopt_conflict": "同名/次数冲突", "zone_competition": "区域竞争",
    "identity_similarity": "身份相似(非战术)",
}


def need(cid, eid, kind, zones=(), filt=None, min_count=1, consume=False,
         reusable=False, condition="", source="", owner="self"):
    return {"cid": int(cid), "eid": eid, "kind": kind, "owner": owner,
            "zones": list(zones or ()), "filter": dict(filt or {}),
            "min_count": int(min_count), "consume": bool(consume),
            "reusable": bool(reusable), "condition": condition,
            "source": source}


def supply(cid, eid, kind, zones=(), filt=None, count=1, random=False,
           to="", text_flag="", source=""):
    return {"cid": int(cid), "eid": eid, "kind": kind,
            "zones": list(zones or ()), "filter": dict(filt or {}),
            "count": int(count or 1), "random": bool(random), "to": to,
            "text_flag": text_flag, "source": source}


def relation(provider, consumer, rtype, variable="", resource="",
             from_zone="", to_zone="", count=1, consumed=False,
             reusable=False, depends_on=(), order_required=False,
             substitutable=True, legal=True, via_effect="", provenance="",
             engine_status="model"):
    return {"provider": int(provider), "consumer": int(consumer),
            "type": rtype, "variable": variable, "resource": resource,
            "from_zone": from_zone, "to_zone": to_zone,
            "count": int(count), "consumed": bool(consumed),
            "reusable": bool(reusable), "depends_on": list(depends_on or ()),
            "order_required": bool(order_required),
            "substitutable": bool(substitutable), "legal": bool(legal),
            "via_effect": via_effect, "provenance": provenance,
            "engine_status": engine_status}


def edge_key(r):
    return (r["provider"], r["consumer"], r["type"], r["variable"],
            r["via_effect"])


def hyperedge(kind, inputs, target=None, requirement=None, provenance="",
              engine_status="model"):
    return {"kind": kind, "inputs": [int(x) for x in inputs or ()],
            "target": None if target is None else int(target),
            "consumed": True, "requirement": dict(requirement or {}),
            "provenance": provenance, "engine_status": engine_status}


def tactic_record(tid, cards, steps, hand_req, extra_req, outputs,
                  external_inputs=(), conditions=(), locks=(), source="",
                  status="candidate", engine=None, goal=None, meta=None):
    return {
        "id": tid, "cards": sorted(set(int(c) for c in cards)),
        "hand_req": {str(int(k)): int(v) for k, v in (hand_req or {}).items()},
        "extra_req": sorted(set(int(c) for c in extra_req or ())),
        "steps": list(steps or ()),
        "outputs": list(outputs or ()),
        "external_inputs": list(external_inputs or ()),
        "conditions": list(conditions or ()),
        "locks": list(locks or ()),
        "source": source, "status": status,
        "engine": engine, "goal": goal, "meta": meta or {},
    }


def axis_record(aid, cards, tactics, external_inputs, outputs, locks,
                roles=None, subaxes=(), conflicts=(), meta=None):
    return {
        "id": aid, "cards": sorted(set(int(c) for c in cards)),
        "tactics": [t.get("id") if isinstance(t, dict) else t
                    for t in tactics],
        "external_inputs": list(external_inputs or ()),
        "outputs": outputs if isinstance(outputs, dict)
        else list(outputs or ()),
        "locks": list(locks or ()),
        "roles": roles or {},
        "subaxes": list(subaxes or ()),
        "conflicts": list(conflicts or ()),
        "meta": meta or {},
    }
