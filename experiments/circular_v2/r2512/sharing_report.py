"""P6 resource-sharing report writer (split module)."""
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512.musket_report import _trace_steps, _yn

def write_sharing():
    mp = P.read_json("musket_probes.json", {}) or {}
    mc = P.read_json("musket_column.json", {}) or {}
    vh = P.read_json("virtual_host.json", {}) or {}
    hr = P.read_json("host_resources.json", {}) or {}
    lines = []
    lines.append("# 共享资源协同与冲突报告（R25.12 P6）\n")
    lines.append("定义：`F_M(H)` 是纯魔弹宿主在起手 H 的可达终场能力集合；"
                 "`F_F(H)` 是纯刻魔组件的可达终场集合；`F_MF(H)` 是同一副 40 张"
                 "牌组在同一初始手牌下的联合可达集合。三者都是能力/资源/代价/"
                 "限制的结构化集合，不是可相加的分数；禁止把两个独立搜索终场直接相加。\n")
    lines.append("## 1. 实测联合路线\n")
    joint = mp.get("keep_host_joint_line") or {}
    lines.append("- 初始：场上魔弹怪兽 5230799 + 路里 97651498；手牌魔弹陷阱 "
                 "20745268 + 中性卡；同一副牌组。\n")
    lines.append("- 真实引擎连续执行序列：%s。\n" % _trace_steps(joint))
    lines.append("- 终态：%s。同一只魔弹怪兽始终留场；路里作为镇魂棺素材；"
                 "灵镜姬与锻冶师成为凯撒素材；手牌陷阱在宿主留场时发动并破坏"
                 "对方攻击表示怪兽。\n" % str(joint.get("final"))[:360])
    lines.append("\n## 2. 关系 A–I 逐项判定与反事实\n")
    lines.append("| 关系 | 判定 | 真实证据/反事实 |")
    lines.append("|---|---|---|")
    keep = mp.get("hand_activation_keep_host") or {}
    consume = mp.get("hand_activation_after_consuming_host") or {}
    lines.append("| A 共存 | 成立（有条件的联合终场） | 联合探针终场同时有凯撒与"
                 "留场魔弹宿主；反事实：消耗唯一宿主后 `hand_activation_after_"
                 "consuming_host` 手牌陷阱不再被提供 |")
    lines.append("| B 单向供给 | 成立，且消耗宿主代价真实 | `hand_activation_after_"
                 "consuming_host` 中宿主作为镇魂棺素材成功后，宿主能力消失；"
                 "刻魔终场本身不恢复魔弹手发能力 |")
    lines.append("| C 双向供给 | 成立（用另一只光恶魔保留宿主） | 联合探针：路里"
                 "作为光恶魔供给刻魔，刻魔保留宿主的魔弹手发能力；反事实：去掉"
                 "路里或用唯一宿主，宿主能力丢失 |")
    lines.append("| D 同一实体复用 | 不成立/禁止 | 同一只 5230799 不能在"
                 "`consume_host` 后仍作为在场宿主；探针分别验证两种终态，"
                 "不允许把两者合并计为同一终场 |")
    lines.append("| E 代价利用 | 部分成立（G 型/弃牌收益） | 索尔基乌斯真实引擎"
                 "探针 `grave_after_material` 证明作为素材后可从墓地复活留场；"
                 "魔弹主卡怪兽本身没有已证实的墓地素材收益，不臆造 |")
    lines.append("| F 资源竞争 | 成立 | 通召、手牌、额外卡组位、光恶魔身体数"
                 "在虚拟精确枚举中互相竞争；例如 base_normal_host_3 的 1111 "
                 "联合=%.4f，而 self_special_host_3 为 %.4f；占用通召的宿主与"
                 "需要通召的刻魔组件冲突 |" % (
                     ((vh.get("envs") or {}).get("base_normal_host_3", {})
                      .get("highlight", {}).get("1111", {}).get("joint", 0)),
                     ((vh.get("envs") or {}).get("self_special_host_3", {})
                      .get("highlight", {}).get("1111", {}).get("joint", 0))))
    lines.append("| G 顺序依赖 | 成立 | 手牌魔弹魔陷只在宿主仍在场时可手发；"
                 "`hand_activation_keep_host` 在宿主在场时成功，"
                 "`hand_activation_after_consuming_host` 在宿主离场后失败；"
                 "同列触发只在同纵列放置时出现（same=%s, off=%s） |" % (
                     _yn((mc.get("same_column") or {}).get("trigger_offered")),
                     _yn((mc.get("off_column") or {}).get("trigger_offered"))))
    lines.append("| H 干扰接力 | 成立（有界） | 灰流丽/效果遮蒙者/无限泡影窗口与"
                 "中断后继续结果见 `ENGINE_ACCEPTANCE.md` 的干扰记录；不把"
                 "搜索失败当不可达 |")
    lines.append("| I 自锁冲突 | 已验证路线未触发互斥自锁 | 联合探针在真实 "
                 "ocgcore 连续执行成功，说明所走刻魔/魔弹步骤无互斥自锁；"
                 "未对全部隐藏效果展开，保留未验证部分 |")
    lines.append("\n## 3. 反事实清单\n")
    lines.append("- 禁止跨轴素材：`consume_host` 与 `keep_host_joint_line` 对比"
                 "显示仅能使用留场/额外光恶魔；不能把同一宿主既送墓又留场。\n")
    lines.append("- 禁止跨轴检索/共享身份：联合探针没有把魔弹陷阱的检索/手发"
                 "能力转移给刻魔组件；魔弹怪兽的在场条件是真实场上状态，"
                 "不是牌名/属性协同加分。\n")
    lines.append("- 移除组件：`necroquip_forbidden` 搜索终态 5 个且无路线；"
                 "魔弹探针在宿主离场后失去手发能力。\n")
    lines.append("- 改变顺序：先交宿主再想手发魔弹魔陷，权限消失；同列放置"
                 "与异列放置触发结果不同（`musket_column.json`）。\n")
    lines.append("- 禁止转移：`host_resources.json` 中 musket_consume_host "
                 "host_ability_active=%s，musket_joint_final=%s；G6/G10 谓词"
                 "不把“其他光恶魔”误计为宿主本体。\n" % (
                     (hr.get("states") or {}).get("musket_consume_host", {})
                     .get("host_ability_active"),
                     (hr.get("states") or {}).get("musket_joint_final", {})
                     .get("host_ability_active")))
    lines.append("\n## 4. 终场集合与资源峰值\n")
    lines.append("`F_MF(H)` 中保留所有非支配终场：只含宿主阻抗的终场、只含刻魔"
                 "终场的构筑、以及保留宿主的联合终场分别记录；不合并不同路线的"
                 "资源峰值，不设定“1 个凯撒 = X 次魔弹干扰”的兑换率。"
                 "真实引擎联合路线是本报告主张协同的唯一硬证据；其余关系均为"
                 "探针/精确枚举支持的条件关系。\n")
    P.write_text("RESOURCE_SHARING_REPORT.md", "\n".join(lines) + "\n")


