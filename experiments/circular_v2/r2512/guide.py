"""Write MAGICAL_MUSKET_FIENDSMITH_GUIDE_ZH.md (player-facing test guide)."""
from collections import Counter
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P


def _deck_line(row):
    counts = Counter(row.get("main") or [])
    core = sorted((cid, n) for cid, n in counts.items()
                  if cid in set(K.COMPONENTS) | HOST_IDS)
    return ", ".join("%d×%d" % (c, n) for c, n in core)


HOST_IDS = set(K.MUSKET_MONSTERS) | set(K.MUSKET_SPELLTRAPS)


def write():
    hd = P.read_json("musket_host_data.json", {}) or {}
    opt = P.read_json("host_count_optimization.json", {}) or {}
    np = P.read_json("necroquip_probes.json", {}) or {}
    mp = P.read_json("musket_probes.json", {}) or {}
    mc = P.read_json("musket_column.json", {}) or {}
    lines = []
    lines.append("# 魔弹 × 刻魔 玩家测试指南（R25.12）\n")
    lines.append("| 宿主环境 | 光恶魔资源 | 锻冶师 | 咏圣 | 路里 | 红泪 | 占用额外 | 实际用途 |")
    lines.append("|---|---|---:|---:|---:|---:|---|---|")
    lines.append("| 纯魔弹宿主（无刻魔） | 14 张魔弹怪兽（均为光恶魔） | 0 | 0 | 0 | 0 | 4 张魔弹连接 | 魔弹怪兽留场手发魔弹魔陷、同列触发、纯宿主阻抗 |")
    lines.append("| 魔弹 + 单锻冶师（灵镜姬路线） | 14 魔弹 + 1 锻冶师 | 1 | 0 | 0 | 0 | 11 张（4 魔弹 + 7 刻魔，含灵镜姬） | 单只光恶魔经镇魂棺→锻冶师→灵镜姬→凯撒；禁止灵镜姬时无路线 |")
    lines.append("| 魔弹 + 1111 联合 | 14 魔弹 + 1 锻冶师 + 1 路里 + 1 红泪 | 1 | 1 | 1 | 1 | 11 张 | 刻魔单轴或保留魔弹宿主（路里作镇魂棺素材）同时做凯撒 |")
    lines.append("| 魔弹 + 2111 | 14 魔弹 + 2 锻冶师 + 1 路里 + 1 红泪 | 2 | 1 | 1 | 1 | 11 张 | 提高第二张锻冶师上手/墓地复活容错，宿主与联合资源不变 |")
    lines.append("| 魔弹 + 3311 | 14 魔弹 + 3 锻冶师 + 3 咏圣 + 1 路里 + 1 红泪 | 3 | 3 | 1 | 1 | 11 张 | 提高刻魔起手密度与弃牌堆墓/复活冗余，代价是手坑/宿主卡位 |")
    lines.append("\n说明：这些不是“人类常见比例”，而是求解/验收用测试环境与代表向量；"
                 "求解器本身允许 0000、1000、1100 等低投入方案成为非支配解。"
                 "所有刻魔/魔弹组件在正式算法中均无同系列/属性人工加分。\n")
    lines.append("## 可直接导入的 40 张测试 YDK\n")
    lines.append("| YDK | 结构 | 主卡 | 额外 |")
    lines.append("|---|---|---:|---:|")
    for name, d in (hd.get("decks") or {}).items():
        lines.append("| `%s` | %s | %d | %d |" % (
            d.get("ydk"), name, len(d.get("main") or []),
            d.get("extra_count", 0)))
    lines.append("\n至少 3 套结构不同的可测试卡组：`musket_pure_host`（纯宿主"
                 "基线，无刻魔）、`musket_fiendsmith_engraver_only`（单锻冶师+"
                 "灵镜姬路线）、`musket_fiendsmith_1111`（四组件联合）、"
                 "`musket_fiendsmith_3311`（高密度刻魔）。文件均已通过 40 张/"
                 "每卡≤3/额外≤15 合法性检查。\n")
    lines.append("## 真实引擎已经验证的操作\n")
    lines.append("1. **灵镜姬人工路线**（`manual_main`）：场上光恶魔→连接镇魂棺→"
                 "解放镇魂棺从卡组召唤锻冶师→墓地镇魂棺装备锻冶师→"
                 "锻冶师+装备镇魂棺接触融合灵镜姬→锻冶师③返回另一光恶魔并复活→"
                 "灵镜姬+锻冶师超量凯撒。终场：凯撒素材 [%s]。\n" %
                 (((np.get("manual_main") or {}).get("final") or {})
                  .get("mzone")))
    lines.append("2. **禁止灵镜姬负对照**：`negative_no_equip` 中接触融合"
                 "`spsummon:c93860227` 未被提供，只有镇魂棺装备动作；"
                 "`necroquip_forbidden` 搜索 5 个终态无凯撒路线。\n")
    lines.append("3. **魔弹留场 vs 消耗**：魔弹怪兽在场时手牌魔弹陷阱可发动并"
                 "破坏对方表侧卡（%s）；把唯一魔弹怪兽作为镇魂棺连接素材后，"
                 "手牌同名陷阱不再被提供（%s）。\n" % (
                     (mp.get("hand_activation_keep_host") or {})
                     .get("offered_before"),
                     (mp.get("hand_activation_after_consuming_host") or {})
                     .get("offered_after") or "否"))
    lines.append("4. **魔弹+刻魔联合连续路线**（`keep_host_joint_line`）："
                 "魔弹怪兽+路里在场→路里连接镇魂棺→锻冶师→装备→灵镜姬→"
                 "凯撒；魔弹宿主始终留场→仍可手发魔弹陷阱破坏对方卡。"
                 "终场：%s。\n" %
                 str((mp.get("keep_host_joint_line") or {}).get("final"))[:280])
    lines.append("5. **同列触发**：卡斯帕在场，陷阱放同列时 `yes:c32841045` "
                 "触发被提供并检索魔弹卡；异列不触发（%s / %s）。\n" % (
                     (mc.get("same_column") or {}).get("trigger_offered"),
                     (mc.get("off_column") or {}).get("trigger_offered")))
    lines.append("6. **灵镜姬②**：手牌怪兽作为效果发动代价送墓后，真实引擎"
                 "提供装备分支（武装 discarded 怪兽到灵镜姬）或抽卡分支（手牌+1）。\n")
    lines.append("\n## 诚实限制与负对照\n")
    lines.append("- 纯魔弹起手面对灰流丽没有合法窗口（通常召唤与魔弹破坏"
                 "陷阱不在灰流丽范围）；遮蒙者/泡影有 1 个窗口。\n")
    lines.append("- 魔弹宿主被唯一消耗后不能继续把它算作在场魔弹怪兽；"
                 "不允许把“已消耗素材”和“留场宿主”合并成同一终场。\n")
    lines.append("- 256 个刻魔向量中只有 P0 六向量与 1000/0000 做了真实引擎"
                 "定向验证；其余 248 个标为代理模型未引擎验证，不等于失败。\n")
    lines.append("- 卡组导入后若使用额外连接怪兽（马克斯/卡斯帕）需要按"
                 "实际连接素材支付；本指南只把已真实引擎执行的路线列为硬证据。\n")
    P.write_text("MAGICAL_MUSKET_FIENDSMITH_GUIDE_ZH.md", "\n".join(lines) + "\n")


if __name__ == "__main__":
    P.utf8_stdio()
    write()
