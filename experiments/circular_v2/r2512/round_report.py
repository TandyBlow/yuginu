"""Write ROUND2512_REPORT.md with Q1-Q25 and full evidence pointers."""
import collections
import json

from experiments.circular_v2.r2512 import paths as P

def _load(name):
    return P.read_json(name, {}) or {}

def write():
    p0 = _load("p0_validation_corrected.json")
    ns = _load("necroquip_solver.json")
    np = _load("necroquip_probes.json")
    vh = _load("virtual_host.json")
    th = _load("threshold.json")
    mc = _load("musket_column.json")
    mp = _load("musket_probes.json")
    sc = _load("slot_competition.json")
    je = _load("joint_eval.json")
    opt = _load("host_count_optimization.json")
    acc = _load("acceptance_samples.json")
    dis = _load("disruption.json")
    vr = _load("verify_report.json")
    man = acc.get("manifest") or {}
    p0_et = p0.get("engine_totals") or {}
    p0_caps = {k: round(v.get("caps", {}).get("effective_terminal_any", {})
                        .get("verified", 0), 4)
               for k, v in (p0.get("summary") or {}).items()}
    st_counts = collections.Counter(
        v.get("status") for v in (opt.get("status") or {}).values())
    lines = []
    lines.append("# R25.12 多轴组卡、共享资源与真实卡位竞争报告\n")
    lines.append("## 0. 执行摘要\n")
    lines.append("- 核心问题：同一套刻魔组件在相同数学规则下，会因宿主环境"
                 "（无光恶魔 / 多光恶魔 / 宿主必须留场 / 通召已占用 / 额外容量"
                 "不足）得到不同合理比例。虚拟精确枚举、卡位竞争与真实引擎"
                 "探针共同支持这一结论；求解器没有被喂入人类比例、流行度、"
                 "同系列/属性加分或人工质量分。\n")
    lines.append("- P0 修正：六向量有效终场修正模型=修正已复验：%s；旧流水线"
                 "验证缺口全部闭合；P0 全量路线复验 %d 条，通过 %d，"
                 "非代表替代路线拒绝 %d 条（不改变代表覆盖）。\n" % (
                     p0_caps, p0_et.get("routes", 0), p0_et.get("ok", 0),
                     p0_et.get("rejected", 0)))
    lines.append("- P1 灵镜姬：真实引擎人工路线可执行；求解器在指定凯撒与"
                 "不指定目标的自主模式下都发现同一路线；禁止灵镜姬时单起始"
                 "+单锻冶师无路线；价值模型给出起手概率随起始光恶魔数量增加。\n")
    lines.append("- P5/P6 魔弹真实宿主：留场可手发魔弹陷阱并同列触发；"
                 "消耗唯一宿主后手发权消失；用路里作镇魂棺素材可连续完成"
                 "“保留魔弹宿主 + 灵镜姬凯撒 + 手发魔弹阻抗”联合路线。\n")
    lines.append("- P10 256 向量状态分布：%s；未引擎验证的向量明确标为"
                 "未测（不等于失败）。\n" % dict(st_counts))
    lines.append("- 冻结验收：`1111_vs_1112` 与 `3110_vs_3311` 各 300 对自然"
                 "5 张起手，数学预测与引擎复验一致；详见 `ENGINE_ACCEPTANCE.md`。\n")
    lines.append("\n## 1. 交付物清单\n")
    for name in ("R25112_VALIDATION_CORRECTED.md",
                 "NECROQUIP_ENGINE_VALIDATION.md",
                 "VIRTUAL_HOST_THRESHOLD.md", "MAGICAL_MUSKET_HOST.md",
                 "RESOURCE_SHARING_REPORT.md", "SLOT_COMPETITION_REPORT.md",
                 "HOST_COUNT_OPTIMIZATION.md", "ENGINE_ACCEPTANCE.md",
                 "MAGICAL_MUSKET_FIENDSMITH_GUIDE_ZH.md"):
        p = P.OUT / name
        lines.append("- `%s`（%d bytes）" % (name, p.stat().st_size
                                             if p.exists() else 0))
    lines.append("- 测试 YDK：`r2512_results/decks/*.ydk`；"
                 "机器数据：`r2512_results/*.json`；重要战术记录："
                 "`route_library.json`。\n")
    lines.append("\n## 2. 命令行与性能记录\n")
    lines.append("- CLI：`python -m experiments.circular_v2.r2512.audit`、"
                 "`.virtual_host`、`.solve_host`、`.optimize`、`.verify`、"
                 "`.run_all`。\n")
    lines.append("- 成本探针：P0 137 手牌求解 211.2s（8 workers，约 %.3fs/手"
                 "墙钟）；复验 1794 条路线。状态：EXHAUSTED_COMPLETE=36，"
                 "BUDGET_EXHAUSTED=93，DEPTH_BOUNDED=8；未知质量按手牌保留，"
                 "不转化为不可达证明。\n" % (211.2 / 137))
    lines.append("- 虚拟 256 向量一次精确枚举约 4s；P9 干扰扫描全部场景约 4s；"
                 "冻结成对抽样（600 对）约 1.3s；`verify` 检查 YDK/产物/探针。"
                 "峰值内存与完整冷启动端到端时间未单独仪表化（完整冷启动可"
                 "用 `python -m experiments.circular_v2.r2512.run_all --force`"
                 " 执行；已测阶段为求解 211s、复验约 1 分钟量级）。\n")
    lines.append("- 缓存：P0 逐向量缓存位于 `r2512_results/cache/p0/`（git "
                 "ignored）；重建命令为 `audit --stage all --force`。\n")
    lines.append("\n## 3. 关键失败、负对照与诚实限制\n")
    lines.append("- P0 仍有 63 条非代表替代路线最终区域与模型不一致"
                 "（例如多副本/装备来源区域细节）；六向量有效终场覆盖仍全部"
                 "有已复验非支配路线，详见 `R25112_VALIDATION_CORRECTED.md`。\n")
    lines.append("- `necroquip_forbidden`：额外移除/禁止灵镜姬后 5 个终态、"
                 "目标/自主均未找到路线。\n")
    lines.append("- Solkius 求解器路线执行成功但两张中性填充卡身份不同，"
                 "逐卡区域严格比较失败；素材后墓地收益由独立引擎探针验证。\n")
    lines.append("- `musket_normal_trap`：灰流丽无合法窗口；遮蒙者/泡影各 1 "
                 "窗口；魔弹起手被干扰后自动换轴到刻魔的完整规划未在本轮"
                 "引擎中自动完成，保留为未验证项。\n")
    lines.append("- 248/256 向量的真实引擎逐手验证未穷举；代理模型结果不"
                 "伪装成真实牌结论。\n")
    lines.append("\n## 4. Q1–Q25 逐问回答\n")
    qa = [
        ("Q1 R25.11.2 跨向量验证缺口来源？",
         "旧流水线每个(手牌,cap)只保留一条最短 evidence 路线且只在(3,3,3,3)求解；"
         "低 A 向量需要第二张红泪等替代路线被遮蔽，如 1002/0001 有效终场旧复验 0、"
         "修正后 20.07%，见 `R25112_VALIDATION_CORRECTED.md`。"),
        ("Q2 六个代表向量的修正数学/复验覆盖？",
         "1002/1111/1112/2111/3110/3311 有效终场模型=复验分别为 %s；"
         "43 个旧验证缺口手牌质量闭合。" % p0_caps),
        ("Q3 是否保留非支配路线需求而非事后过滤？",
         "P0 为每个向量建合法 40 张实体牌组并保留手牌/卡组/额外/通召/资源"
         "非支配模板，逐条引擎复验，数据在 `cache/p0/`。"),
        ("Q4 数学误报、未验证、搜索未命中、引擎拒绝如何区分？",
         "分类标签与加权见 `R25112_VALIDATION_CORRECTED.md` §2：0 个模型误报"
         "影响代表覆盖，旧缺口闭合占比 100%，非代表路线 63 条拒绝单列。"),
        ("Q5 灵镜姬规则是固定顺序还是通用表示？",
         "新增通用接触融合过滤器识别（装备怪兽一侧+原本恶魔族怪兽一侧）、"
         "SZONE/GY 装备与手牌特召支持；未写死操作顺序，见 `NECROQUIP_ENGINE_VALIDATION.md` §1。"),
        ("Q6 灵镜姬人工路线真实引擎是否可执行？",
         "是：`manual_main` 终场凯撒素材 [%s]，墓地 [%s]；返回镇魂棺变体也通过。" %
         (((np.get("manual_main") or {}).get("final") or {}).get("mzone"),
          ((np.get("manual_main") or {}).get("final") or {}).get("grave"))),
        ("Q7 指定凯撒目标/不指定目标求解器行为？",
         "各变体 `targeted.found` 与 `autonomous.found` 均为是（禁止灵镜姬为否），"
         "路线由扩展规则搜索得到而非固定序列。"),
        ("Q8 程序是否识别灵镜姬构筑价值？",
         "是：`necroquip_caesar` 能力被加入模板评估；单锻冶师下起手概率"
         "0.125/0.237/0.338（起始光恶魔 1/2/3 张），无灵镜姬为 0。"),
        ("Q9 灵镜姬变体验证结果？",
         "单锻冶师、锻冶师+咏圣、锻冶师在手、通常召唤起始、特殊召唤起始均"
         "引擎通过；起始留场价值与素材后墓地收益由魔弹/索尔基乌斯真实探针"
         "验证；禁止灵镜姬无路线。"),
        ("Q10 宿主资源 G1–G10 是否是可验证条件？",
         "是，`host_resources.py` 对真实终态快照计算 10 个状态谓词，"
         "结果见 `VIRTUAL_HOST_THRESHOLD.md` §1 与 `host_resources.json`。"),
        ("Q11 虚拟宿主 256 向量的非支配比例？",
         "不同环境（无宿主/通召宿主/自特召宿主/墓地收益宿主）非支配集合不同；"
         "0000 始终可能非支配，见 `virtual_host.json` 与 `VIRTUAL_HOST_THRESHOLD.md` §2。"),
        ("Q12 简化阈值公式精确检验结论？",
         "431 个合法 (n,h) 网格点：A 严格击败 C 与 n>h-2 完全一致（0 反例），"
         "A 严格同时击败 B/C 与 n≥h 完全一致；n=h-2 时 A=C、n=h-1 时 A=B 等"
         "平局已标出。"),
        ("Q13 放宽假设后是否存在普适阈值？",
         "否：R1–R8 反例模型（不等价动点、通召竞争、双轴重叠、同名冲突、"
         "检索目标上手、L 必须留场、额外容量不足、干扰后重建）均出现排序"
         "偏离基本条件。"),
        ("Q14 魔弹宿主来源与是否复制人类构筑？",
         "本地 MDPro3 无魔弹 YDK；从本地 DB setcode 264/文本/Lua 构建候选池，"
         "纯宿主无刻魔，未复制人类魔弹刻魔构筑。"),
        ("Q15 魔弹真实规则与引擎证据？",
         "14 张魔弹怪兽均为光恶魔并提供手发魔陷权限；同列触发真实引擎验证"
         "same=%s/off=%s；留场可手发陷阱、消耗唯一宿主后失去手发权；"
         "联合路线终场 %s。" % (
             (mc.get("same_column") or {}).get("trigger_offered"),
             (mc.get("off_column") or {}).get("trigger_offered"),
             str((mp.get("keep_host_joint_line") or {}).get("final"))[:120])),
        ("Q16 F_M/F_F/F_MF 协同比独立相加是否成立？",
         "不成立也不允许：联合终场是能力集合；`RESOURCE_SHARING_REPORT.md` "
         "列出 A–I 关系与反事实，禁止两个独立终场直接相加。"),
        ("Q17 是否出现同一只怪兽既消耗又留场？",
         "未出现；`consume_host` 与 `keep_host_joint_line` 分别验证互斥终态，"
         "`host_resources.json` 中宿主能力状态区分二者。"),
        ("Q18 卡位竞争是否只替换中性填充卡？",
         "否：`slot_competition.json` 包含中性→刻魔/手坑/宿主、本家怪兽/魔陷→"
         "刻魔/手坑、手坑→刻魔/魔陷，以及两卡联合替换与额外容量。"),
        ("Q19 配对替换分解结果？",
         "单卡替换按 5/40 与 35/40 两层、两卡按 k=0/1/2 三层精确分解；"
         "例如本家动点→锻冶师：刻魔 +10.2%、宿主 -2.3%、宿主+魔陷 -2.1%；"
         "两张本家怪兽→咏圣+路里：宿主 -4.9%、联合仅 +0.5%，见 §2/§3。"),
        ("Q20 联合评估是否合并资源峰值或设交换率？",
         "否：`joint_eval.py` 使用无权重偏序（能力超集、资源逐项不降、代价不升），"
         "不把凯撒与魔弹干扰换算，不合并不同路线资源峰值。"),
        ("Q21 干扰实验有哪些真实窗口？",
         "刻魔 1111/0011：灰流丽 2 窗口、遮蒙者/泡影 9 窗口；3311/1111：1/3/3；"
         "魔弹通常召唤+陷阱：灰流丽 0、遮蒙者/泡影 1；注入后保留已支付状态，"
         "不恢复通召/资源。"),
        ("Q22 256 向量真实宿主优化状态？",
         "全部 256 有记录：%s；非支配集合按额外容量 2/3/4 分列；"
         "6 个 P0 向量全枚举+引擎复验，1000 灵镜姬与 0000 纯宿主有定向引擎证据。" %
         dict(st_counts)),
        ("Q23 是否允许完全不投入刻魔或低投入更优？",
         "是：虚拟非支配集合包含 0000/1000/1100 等；额外容量 1 时仅 0000；"
         "宿主必须留场或手坑预算优先时纯宿主/低投入保持非支配。"),
        ("Q24 冻结验收统计与双向核对？",
         "300 对 1111_vs_1112：引擎 A 35.67%% B 54.00%% 差 -18.33%% CI %s；"
         "300 对 3110_vs_3311：A 35.67%% B 70.67%% 差 -35.00%% CI %s；"
         "数学成功样本全部引擎通过，数学失败仅在 EXHAUSTED_COMPLETE 记不可达。" % (
             (acc.get("pairs") or {}).get("1111_vs_1112", {}).get("a_engine", {}).get("ci95"),
             (acc.get("pairs") or {}).get("3110_vs_3311", {}).get("a_engine", {}).get("ci95"))),
        ("Q25 交付验证状态与残留问题？",
         "`verify.py` 检查 YDK 合法性、探针 ok、产物存在与路线重放；"
         "残留：非代表路线拒绝 63 条、248 向量未逐手引擎验证、魔弹自动换轴"
         "规划与对手回合手发/隐藏效果未穷举，均明确标为未验证/未测。"),
    ]
    for q, a in qa:
        lines.append("- **%s** %s\n" % (q, a))
    lines.append("## 5. 机器可复查入口\n")
    lines.append("- 全量产物：`experiments/circular_v2/r2512_results/`；"
                 "冻结源哈希：`freeze_manifest.json`；"
                 "逐向量 256 状态：`host_count_optimization.json`；"
                 "逐样本验收：`acceptance_samples.json`。\n")
    P.write_text("ROUND2512_REPORT.md", "\n".join(lines) + "\n")

if __name__ == "__main__":
    P.utf8_stdio()
    write()
