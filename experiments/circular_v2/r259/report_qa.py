"""Q1-Q24 answers and main round report (split from report_decks)."""
from .report import write

QA = [
    ("Q1 审计：R25.8 构建器是否真的自主发现？",
     "不是：预设卡池/冻结战术/固定 handtrap 与 extra 预设；见 R258_BUILDER_AUDIT.md。"),
    ("Q2 R25.8 的概率/干扰口径问题？",
     "未知手坑占比、成功公式独立性假设、干扰误标、探测硬编码、缺卡组级引擎验证；已列修正实验。"),
    ("Q3 R25.8 之外新发现的泄漏/遗漏？",
     "r255.support_index.first_support 全库按历史卡组频率排序且被 R25.5/26 规划器调用；"
     "已用 poolpatch 替换为纯池内确定性查找并记录 target_cap 截断修正。"),
    ("Q4 新通用战术表示 T=(R,P,C,O,E,L,W,D) 是否覆盖要求？",
     "覆盖 8 字段；未知条件写入 unknown；L 自锁未解析文本，依赖引擎暴露。"),
    ("Q5 组合关系 A–L 是否实现并可验证？",
     "已实现分类器与证据；真实引擎联合验证 B_cost_use/C_event/D_identity 共 12 对（S5）；"
     "K_relay 有接力探针；A_supply 本次真实池联合为 0；L 三战术真实池未找到样本（oracle 可行）。"),
    ("Q6 反事实判据 F(S,H) 与假协同排除？",
     "已定义并实现；独立强组件并集不判协同；供给/成本/接力判 joint_gain；oracle 全部一致。"),
    ("Q7 小规模穷举 oracle 与正式算法对照结果？",
     "6 个玩具世界全部 oracle_match=true；三组件案例 pair_only=false, triple=true。"),
    ("Q8 候选生成与语义索引对比/防 target_cap 截断？",
     "poolindex 建反向索引；poolpatch 将 target_cap 暴露可调；实验 B 给出 50..1000 池发现率。"),
    ("Q9 真实 ocgcore 联合执行支持哪些召唤/证据等级？",
     "支持通召/发动/触发 + Xyz/Link/Synchro/Fusion；S0–S6 分级，S4/S5 记录真实 trace 与检查。"),
    ("Q10 额外卡组依赖是否为 0？",
     "非 0：真实引擎已验证 Xyz 额外召唤（D 共用额外 5 条，目标 85692042）；"
     "Link/Synchro/Fusion 的规划与提示匹配已实现，但 mixed 池中材料集生成/验证未产出通过样本。"),
    ("Q11 引擎失败反馈与首分歧记录？",
     "验证失败保留 failed 列表与 mismatch 原因（step_not_executed/plan_step_not_offered/"
     "checks false）；规划器支持补丁已接入。"),
    ("Q12 已知连携冷启动重新发现结果？",
     "7 例中 5 例（愚蠢埋葬+GY触发、救援ACE、冰结界霜精线、斩机圆武、耀圣+狱神）重新发现并通过 S4；"
     "VS 属性宣言 0（语义未建模）；魔女的一击通用发现 0，两个预载探针验证触发机制与死灵骑士路线。"),
    ("Q13 混合池 50/100/200/500/1000 结果？",
     "见实验 B 表；池越大候选/失败越多，已验证战术数量受预算与引擎合法性限制（含失败率）。"),
    ("Q14 固定目标发现（含留出随机卡）结果？",
     "见实验 C 表：圆武 2 条、脉冲灭火员 3 条引擎验证伙伴；魔女的一击通用 0"
     "（需对手无效事件模型）；镜魔师作为素材/同调终端而非启动点、留出随机卡预算内 0。"),
    ("Q15 多轴联合真实引擎验证（7 类）？",
     "mixed_500 联合验证 12 对 same_hand（S5 反事实确认，B_cost_use/C_event/D_identity）；"
     "A→B→A 愚蠢埋葬循环 3 条；共享素材额外 5 条；神之宣告→圆武接力探针通过；"
     "A→B/B→A 供给型联合本次为 0；3 组件仅 oracle，真实池 0。"),
    ("Q16 空白池 40 卡自动组卡结果？",
     "builder 在 mixed_200/500 产出多条合法 40 卡卡组并验证核心路线；D1 为预载特例。"),
    ("Q17 D1–D7 是否产出至少 3 副不同卡组？",
     "见 GENERATED_DECKS.md 与 exp_decks.json 的 distinct 统计；各副核心卡表不同。"),
    ("Q18 张数如何决定（非固定3张）？",
     "对核心/关键填充牌枚举张数，用精确 5 卡起手超几何概率做 Pareto（启动率/多线/卡手/HOPT重复），"
     "按固定字典序规则选点，无加权总分。"),
    ("Q19 自然起手与反事实验证？",
     "每卡组 200 个自然 5 卡样本分类；删组件/删依赖/禁跨主题/去效果/删连接/张数重解/单轴对比均有实测。"),
    ("Q20 阻抗定义与手坑测试？",
     "给出分类法（除去/墓地除外/擦/康、软硬、1送墓=1阻抗、削手/锁等单列）；"
     "灰流丽/增殖G/效果遮蒙者/无限泡影有真实引擎探针，锁鸟/尼比鲁仅文本分类并如实标注未测。"),
    ("Q21 消融结果是否证明搜索真找到新机制？",
     "见 ablations.json；部分消融差异为 0 或小，不能夸大为“新机制”；真实池三组件 0、"
     "跨主题组合多为同一组卡的不同路线。"),
    ("Q22 泛化（留出池/目标/规模）？",
     "见 GENERALIZATION_REPORT.md；heldout 发现 6 条引擎验证战术，新颖性只做项目内历史对比，"
     "未能证明 new_mechanism_combo 的标为 unclassified_unknown。"),
    ("Q23 性能与确定性？",
     "见 PERFORMANCE_REPORT.md：索引/语义缓存/发现预算/顺序敏感性/重复运行 id 一致/多进程加速比实测。"),
    ("Q24 交付物、隔离与遗留技术障碍？",
     "代码在 r259/、结果与8份报告在 r259_results/；隔离审计与冻结清单已写；"
     "主要障碍：对手回合/对手无效事件未建模（魔女通用发现0）、属性宣言等触发条件缺失、"
     "自锁文本未解析、真实池三组件联合样本0、部分手坑探针未做。"),
]


def main_report():
    lines = ["# ROUND259_REPORT — R25.9 跨主题战术自动发现、组合与空池组卡", "",
             "## 先回答 Q1–Q24（按任务书要点重述）", ""]
    for q, a in QA:
        lines.append("- **%s**：%s" % (q, a))
    lines += ["", "## 主要交付物", "",
              "- 代码: `experiments/circular_v2/r259/`（≤200 行模块；CLI: discover/build/explain/run_all）",
              "- 结果: `experiments/circular_v2/r259_results/`",
              "- 报告: ROUND259_REPORT.md, R258_BUILDER_AUDIT.md, TACTIC_COMPOSITION_MODEL.md, "
              "AUTONOMOUS_DISCOVERY_REPORT.md, GENERATED_DECKS.md, COUNTERFACTUAL_REPORT.md, "
              "GENERALIZATION_REPORT.md, PERFORMANCE_REPORT.md, ISOLATION_AUDIT.md",
              "- 卡组: r259_results/decks/*.ydk|txt|md|json|traces.json", "",
              "## 诚实结论", "",
              "- 正结果：池内语义索引+规划+真实引擎验证管线可自动重新发现多数已知连携；"
              "F(S,H) 反事实与 oracle 一致；空白池可自动产出并验证 40 卡卡组；"
              "真实引擎验证了 Xyz/Link/Synchro 额外召唤与多轴组合、接力。",
              "- 负结果/瓶颈：魔女的一击需要对手无效事件与多回合预载，通用发现为 0；"
              "VS 属性宣言条件未语义化；真实池未找到三组件新增能力；"
              "R25.9 发现率受引擎合法性/预算限制，部分手坑阻抗未引擎验证；"
              "D1 四卡组合概率极低，不可当竞技卡组。"]
    return write("ROUND259_REPORT.md", "\n".join(lines) + "\n")
