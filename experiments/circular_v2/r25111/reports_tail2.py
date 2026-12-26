"""Generate R25.11.1 count/host/performance/player reports."""
import json

from experiments.circular_v2.r25111 import paths as P
from experiments.circular_v2.r25111.reports_lib import W, J


def run():
    disc = J("discovery_results.json") or {}
    probes = J("terminal_probes.json") or {}
    reopt = J("count_reopt_old_arrays.json") or {}
    goals = disc.get("goals") or []
    gm = {g["label"]: g for g in goals}
    # COUNT_REOPTIMIZATION
    st = reopt.get("stages") or {}
    rl = ["# 投入数量重新优化（R25.11.1 P9）", "",
          "- 重要限制: 未用新终场模型/新路线库重跑 16384 向量（阶段 A–G 全量"
          "未完成）。以下是对旧 R25.11 数值数组的后处理归类，仍受旧 expand/"
          "旧 185 条件局限，不能作为新推荐。",
          "- 向量数: %s；条件数: %s。" % (
              reopt.get("n_vectors"), reopt.get("condition_counts")), ""]
    for name, v in st.items():
        rl.append("## %s" % name)
        rl.append("- 向量数 %s，主导/被支配确定性=%s" % (
            reopt.get("n_vectors"), v.get("n_dominated_sure")))
        for r in (v.get("top") or [])[:3]:
            rl.append("  - top vec=%s slots=%s n_pos=%s sum_U=%s max_U=%s"
                      % (r.get("vec"), r.get("slots"), r.get("n_pos"),
                         r.get("sum_U"), r.get("max_U")))
    rl += ["", "## 单组件 0/3 份对比（C2 能力子集，条件均值 0 与 3 份）", ""]
    for k, v in (reopt.get("C2_best_by_copy_count") or {}).items():
        rl.append("- %s: 0份最佳=%s, 3份最佳=%s" % (
            k, v.get("0"), v.get("3")))
    rl += ["", "- 结论: 旧数组上 C2 仍偏好全 3 份、0 份组件最大值较低；"
           "但该结论没有使用新终场/额外/宿主模型，不能回答“修正后是否仍"
           "零锻冶师”。", ""]
    W("COUNT_REOPTIMIZATION.md", rl)

    W("HOST_DEPENDENCY_REPORT.md", [
        "# 宿主依赖与通召竞争（R25.11.1 P10 状态）", "",
        "- 未执行真实宿主实验（冰结界/斩机/耀圣/VS 等 YDK 的宿主统计、"
        "槽位竞争、宿主通召占用与干扰后接力均未运行）。",
        "- 已做部分证据: 单卡对照显示路里/魏丝/红泪禁通召=0 路线；"
        "赫赫君王装备路线 H3 在 normal_used=false 时完成；H4 走 to_hand "
        "分支后需通召红泪完成。",
        "- 因此无法给出“同一卡在不同宿主的合理投入数是否变化”的结论，"
        "也不填写虚构宿主结果。", ""])

    W("PERFORMANCE_REPORT.md", [
        "# 性能与工程（R25.11.1 P13 状态）", "",
        "- 本轮新增/实测耗时: 自主发现 %.2fs（singles+goals）；引擎终场探针"
        " %.2fs；修复后引擎验收 160 job/114 复验 %.2fs（基线 90.57s）；"
        "旧 R25.11 路线库 119.83s/319228 模板、特征 378.8s、数量模型 57.81s"
        "（未重测）。" % (disc.get("seconds", 0),
                         probes.get("seconds", 0),
                         (J("engine_acceptance_after.json") or {}).get(
                             "seconds", 0) or 0),
        "- 修复后验收加速来自分支意图/特召限制正确后少走重试，不代表算法"
        "复杂度重构。",
        "- 未完成: cost_only 内存重构、进程间共享/序列化优化、peak RSS "
        "测量、并发自适应、磁盘增量写；未提交可重建大中间文件。",
        "- 复现命令: `python -m experiments.circular_v2.r25111.run_all`。", ""])

    zh = ["# 刻魔组件玩家报告（R25.11.1 可验证版）", "",
          "本报告只写真实引擎验证或程序求解并验证的路线，不把任意动作当作"
          "有效展开。", "", "## 已确认可打出的路线", ""]
    for lab, title in (
            ("H1_eng_2lvl6", "锻冶师一卡 → 两只6星恶魔（终场：大气吸收者 + "
             "落泪之日，大圣棺装备）"),
            ("H2_eng_caesar", "锻冶师一卡 → 两素材 凯撒（取除素材无效）"),
            ("H3_eng_desirae_equip", "锻冶师一卡 → 赫赫君王 + 大圣棺装备"),
            ("H4_tract_desirae_equip", "咏圣一卡 → 赫赫君王 + 大圣棺装备"
             "（需走落泪之日回手分支并通召红泪）"),
            ("H6_lacrima_caesar", "红泪一卡通召 → 两素材 凯撒"),
            ("H7_tract_unchained", "咏圣一卡（破械混编）→ 破械神王 阎摩")):
        g = gm.get(lab)
        if not g:
            continue
        zh.append("- %s: %s（引擎复验=%s）" % (
            title, "可打出" if g.get("goal_met") else "未找到",
            (g.get("verifies") or [{}])[0].get("ok")))
    zh += ["- 凯撒 2 素材真实引擎验证可连续无效两次，第三次因无素材不再"
           "提供发动。",
           "- 大圣棺装备的赫赫君王在装备期间不能被对方效果遮蒙者取对象；"
           "装备被旋风破坏后可以被取对象。",
           "", "## 未达成或与资料冲突", "",
           "- 路里单卡（无通召）没有任何路线；允许通召时可达 大气吸收者+"
           "大圣棺，但未达成本轮目标的“赫赫君王+大圣棺”。",
           "- 红泪单卡可通召→镇魂棺；红泪→凯撒可达；红泪→赫赫君王+装备未"
           "在预算内找到。",
           "- 本地卡库的赫赫君王没有“同时无效两张表侧卡”效果，与外部攻略"
           "描述冲突；以本地数据为准，未伪造该能力。",
           "", "## 投入数量", "",
           "- 旧 R25.11 的投入比例来自已被证明无效的 expand/旧标签模型，"
           "本轮没有用新终场模型重算 16384，因此不给出新推荐数量；"
           "旧比例不能绕过这个限制直接使用。", ""]
    W("FIENDSMITH_PLAYER_REPORT_ZH.md", zh)
    return {"ok": True}
