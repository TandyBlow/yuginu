"""P1 24-stage Lurrie failure table."""


def stages_24(native, r10, f1, probe):
    data = dict(native)
    data.update({
        "apply_cap": r10["n_states"], "first_layer": r10,
        "formal_first_layer": f1, "forced_probe": probe,
        "beam_prune": "Lurrie absent from 16 first-layer states; never "
                      "reaches beam/core ranking",
        "state_score": "Lurrie state after discard has no field/extra body; "
                       "not in top 16 by score",
        "state_merge": "not reached (dedup only after truncation)",
        "dominance": "not implemented in R25.10 search module",
        "trigger_pending": "R25.10 has no pending queue; trigger appears as "
                           "ordinary action when branch state exists",
    })
    us = native["useful_score"]
    sd = native["sig_dedup"]
    cap = native["search_cap"]["cap"]
    sts = [
        ("01_cdb_entity", "数据库实体存在", "PASS", "97651498/99 rows"),
        ("02_alias", "alias 关系解析", "PASS", "499 alias=97651498"),
        ("03_raw_script", "原始 Lua 脚本", "PASS", "两份脚本内容相同"),
        ("04_v2_parse", "V2 效果解析", "PASS", "e1 TO_GRAVE summon_self"),
        ("05_trigger_sem", "丢弃触发语义", "PASS",
         "self_trigger=True, tkind=grave"),
        ("06_search_filter", "检索过滤枚举", "PASS",
         "%d 个合法目标" % native["legal_targets"]),
        ("07_useful_score", "人工价值排序", "FAIL",
         "路里 score=%s rank=%s/%s" % (us["score"], us["rank"],
                                       us["total"])),
        ("08_search_cap", "search_cap 截断", "FAIL",
         "仅取前 %s，路里未入选" % cap),
        ("09_target_cap", "target_cap 截断", "FAIL",
         "target_cap=8（被 search_cap 覆盖）"),
        ("10_sig_dedup", "效果签名去重", "FAIL",
         "498/499 同签名 %s，且 %d 张同签名" % (
             sd["signature"], len(sd["same_signature"]))),
        ("11_apply_cap16", "apply_moves 结果截断 16", "FAIL",
         "第一步仅 %s 状态" % r10["n_states"]),
        ("12_first_layer_beats", "首层是否含路里", "FAIL",
         "首层 %s 状态，has_lurrie=%s" % (r10["n_states"],
                                       r10["has_lurrie"])),
        ("13_beam_order", "beam/core 排序", "FAIL",
         "未进入前沿，无法参与 beam"),
        ("14_state_score", "状态评分排序", "FAIL",
         "路里状态无场值，排序靠后"),
        ("15_capability_sig", "能力签名去重", "FAIL", "未到达该阶段"),
        ("16_state_merge", "状态合并", "FAIL", "未到达该阶段"),
        ("17_dominance", "支配剪枝", "N/A", "R25.10 无支配剪枝"),
        ("18_trigger_queue", "丢弃待处理触发", "FAIL",
         "正式模型发现 %d 条路里待处理触发；R25.10 未入队但分支存在时可展开"
         "为 action" % len(f1["lurrie_pending"])),
        ("19_trigger_legal", "强制触发合法", "PASS",
         "probe after_discard_moves=%s" % probe.get("after_discard_moves")),
        ("20_self_special", "路里自特召", "PASS",
         "after_trigger_field=%s" % probe.get("after_trigger_field")),
        ("21_link_zhenhun", "Link 镇魂棺", "PASS",
         "强制展开后可得；formal route verified"),
        ("22_continuation", "红泪/锻冶师/大圣棺续行", "PASS",
         "可复现，引擎已验证"),
        ("23_endpoint", "大气吸收者/布幽/天国之乱", "PASS",
         "r25101-544a3bb7f867 engine ok"),
        ("24_report", "R25.10 报告遗漏", "FAIL",
         "原报告仅给魏丝路线，遗漏路里路线"),
    ]
    return {"stages": [{"id": i, "name": n, "status": s, "evidence": e}
                       for i, n, s, e in sts], "numbers": data}
