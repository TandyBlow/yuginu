"""Reporting and zone-fact helpers for route space measurement."""


def _zone_constraint_facts(rep, root, corpus):
    from .semantics import SemanticIndex
    from .core import ROUTE_CODES
    idx = SemanticIndex(root=root, corpus=corpus)
    out = {"self_special_center_only": [], "effect_requires_center": [],
           "level_change_target_center": [], "raw_center_sequence_refs": {}}
    try:
        for name, code in ROUTE_CODES.items():
            fact = idx.card(code)
            ss = fact.get("self_special")
            if ss and ss.get("center_only"):
                out["self_special_center_only"].append(code)
            for e in fact.get("effects", ()):
                if e.get("condition_requires_center"):
                    out["effect_requires_center"].append(
                        {"code": code, "effect_id": e["id"], "kind": e["kind"]})
                lc = e.get("level_change")
                if lc and lc.get("target_seq") == 2:
                    out["level_change_target_center"].append(
                        {"code": code, "effect_id": e["id"],
                         "delta": lc["delta"]})
            raw = idx.raw_lua(code)
            cnt = raw.count("GetSequence()==2") + raw.count("GetSequence() == 2")
            if cnt:
                out["raw_center_sequence_refs"][str(code)] = cnt
    finally:
        idx.close()
    out["center_required_cards"] = sorted(
        {x if isinstance(x, int) else x["code"]
         for x in out["self_special_center_only"]} |
        {x["code"] for x in out["effect_requires_center"]} |
        {x["code"] for x in out["level_change_target_center"]})
    out["place_pruning_safe"] = False
    out["place_pruning_reason"] = (
        "center sequence 2 is referenced by self-special masks, trigger "
        "conditions and level-change targets; collapsing main zones changes "
        "legality/reachability")
    return out


def render_space_zh(out):
    lines = [
        "# R7 路线响应空间测量", "",
        f"- 卡组: {out['deck']}",
        f"- 合法完整复现: {out['legal']}，语义步数: {out['steps']}",
        f"- 引擎提示总数: {out['prompts_total']}（真实决策 {out['decisions']}，"
        f"被迫/单一操作 {out['forced_operations']}，决策占比 {out['decision_ratio']}）",
        f"- 原始分支乘积: {out['raw_branch_product']} (log10={out['raw_branch_log10']})",
        f"- 单步最大原始选项数: {out['max_raw_choices']}",
        f"- 位置选择决策: {out['position_choices']}，素材/选卡决策: "
        f"{out['material_or_card_choices']}，效果发动决策: "
        f"{out['activation_choices']}，含 no_chain 的连锁决策: "
        f"{out['optional_chain_decisions']}",
        "", "## 每步分支", "",
        "| step | kind | prompts | decisions | forced | product | max | types |",
        "|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for step, v in out["per_step"].items():
        types = ", ".join(f"{k}:{n}" for k, n in sorted(v["prompt_types"].items()))
        lines.append(
            f"| {step} | {v['semantic_kind']} | {v['prompts']} | "
            f"{v['decisions']} | {v['forced']} | {v['raw_product']} | "
            f"{v['max_raw_choices']} | {types} |")
    lines += ["", "## 决策类型成本", "",
              "| prompt | count | branch_sum | branch_product | max_branch |",
              "|---|---:|---:|---:|---:|"]
    for k, d in sorted(out["decision_types"].items()):
        lines.append(f"| {k} | {d['count']} | {d['branch_sum']} | "
                     f"{d['branch_product']} | {d['max_branch']} |")
    z = out["zone_constraints"]
    lines += ["", "## 区域约束（站位不可安全合并）", "",
              f"- 自跳限定中央: {z['self_special_center_only']}",
              f"- 效果条件要求中央: {z['effect_requires_center']}",
              f"- 升星目标限定中央: {z['level_change_target_center']}",
              f"- 脚本 GetSequence()==2 引用: {z['raw_center_sequence_refs']}",
              f"- 安全 place 剪枝: {z['place_pruning_safe']} — "
              f"{z['place_pruning_reason']}"]
    return "\n".join(lines) + "\n"
