"""Write MAGICAL_MUSKET_HOST.md and RESOURCE_SHARING_REPORT.md (P5/P6)."""
from experiments.circular_v2.r2512 import paths as P

HOST = 5230799
TRAP = 20745268


def _yn(x):
    return "是" if x else "否"


def _probe_rows(mp):
    rows = []
    keep = mp.get("hand_activation_keep_host") or {}
    consume = mp.get("hand_activation_after_consuming_host") or {}
    joint = mp.get("keep_host_joint_line") or {}
    rows.append(("魔弹宿主在场，手牌魔弹陷阱激活",
                 keep.get("offered_before"), keep.get("activated"),
                 keep.get("final")))
    rows.append(("唯一魔弹宿主作为镇魂棺连接素材后，手牌同名陷阱是否仍可发动",
                 consume.get("offered_before"), consume.get("activated"),
                 consume.get("final")))
    rows.append(("保留魔弹宿主，用另一只光恶魔连接镇魂棺并完成凯撒+灵镜姬联合终场",
                 joint.get("trap_offered"), joint.get("trap_used"),
                 joint.get("final")))
    return rows


def _trace_steps(doc):
    out = []
    for t in doc.get("trace") or []:
        n = str(t.get("note") or "")
        if n.startswith("do_") or "pick_" in n or n in ("link_requiem",
                                                       "activate_trap"):
            out.append("%s:%s" % (n, t.get("choice")))
    return " → ".join(out[:30])


def write_musket():
    hd = P.read_json("musket_host_data.json", {}) or {}
    mp = P.read_json("musket_probes.json", {}) or {}
    mc = P.read_json("musket_column.json", {}) or {}
    lines = []
    lines.append("# 魔弹（Magical Musket）真实宿主实验（R25.12 P5）\n")
    lines.append("## 1. 数据来源与候选池\n")
    lines.append("- 本地 MDPro3 `Deck` 目录 15 个 YDK 中未发现魔弹卡组；"
                 "因此从本地数据库的 setcode/Lua/效果/额外流程构建魔弹候选池"
                 "（核心 setcode 264）。未复制任何人类魔弹刻魔卡组作为程序输出。\n")
    lines.append("- 纯宿主测试卡组 `musket_pure_host.ydk` 不含任何刻魔卡；"
                 "联合测试卡组仅作为独立验收环境。所有测试卡组均为合法 40 张主卡组，"
                 "见 `r2512_results/decks/*.ydk`。\n")
    lines.append("\n## 2. 卡牌与真实规则（本地文本/引擎）\n")
    lines.append("| cid | 名称 | 类型 | 光恶魔 | 关键效果摘要 |")
    lines.append("|---|---|---|---|---|")
    for cid, meta in (hd.get("card_texts") or {}).items():
        desc = (meta.get("desc") or "").replace("\n", " / ")
        lines.append("| %s | %s | %s | %s | %s |" % (
            cid, meta.get("name"), meta.get("type"),
            _yn(meta.get("is_light_fiend")), desc[:180]))
    lines.append("\n真实规则要点：\n")
    lines.append("1. 7 只魔弹主卡组怪兽全部为光属性恶魔族（LIGHT Fiend）；"
                 "各自①效果是在怪兽区存在时允许自己·对方回合从手牌发动魔弹魔陷，"
                 "这是宿主能力，不等于卡牌本身能无代价手发。\n")
    lines.append("2. 每只主卡组魔弹怪兽②效果要求“和这张卡相同纵列有魔法·陷阱卡"
                 "发动”；同列触发按卡名 1 回合 1 次。位置/纵列是真实规则条件，"
                 "不是人为加分。\n")
    lines.append("3. 额外怪兽：马克斯（Link-1，8 星以下魔弹 1 只）连接召唤时检索"
                 "魔弹魔陷或特召魔弹怪兽；魔弹恶魔 卡斯帕（Link-2，含光恶魔的"
                 "怪兽 2 只）连接召唤时从手卡/卡组选 2 张魔弹卡（含怪兽），"
                 "1 只特召、另 1 张在对方场上盖放；两者在场也提供手牌发动能力。"
                 "卡斯帕的连接素材可包含光恶魔，因此与刻魔素材/身体竞争。\n")
    lines.append("4. 魔弹魔陷多数带“自己场上有魔弹怪兽存在的场合”或对象限制，"
                 "部分卡名 1 回合只能发动 1 张；无效/破坏/除外的阻抗依赖宿主怪兽"
                 "仍在场与手牌/墓地/纵列条件。\n")
    lines.append("5. 对手依赖：同列触发需要对方/自己发动或存在对应纵列卡；"
                 "卡斯帕还会把卡盖到对方场上；萨米尔在对方结束阶段按本回合发动"
                 "魔弹魔陷数量抽卡。\n")
    lines.append("\n## 3. 真实引擎探针结果\n")
    lines.append("| 操作 | 手牌发动被提供 | 实际执行 | 终态（己方区域） |")
    lines.append("|---|---|---|---|")
    for label, off, act, fin in _probe_rows(mp):
        lines.append("| %s | %s | %s | %s |" % (
            label, off or "否", _yn(act),
            str(fin)[:260]))
    lines.append("\n- 同列/异列探针（`musket_column.json`）："
                 "同一纵列放置陷阱时，卡斯帕的同列触发 `yes:c32841045` 被提供="
                 "%s，最终手牌检索到 32841045；异列放置时触发被提供=%s。\n" % (
                     _yn((mc.get("same_column") or {}).get("trigger_offered")),
                     _yn((mc.get("off_column") or {}).get("trigger_offered"))))
    lines.append("- 联合路线操作序列：%s。完整机器 trace 见 "
                 "`musket_probes.json` 的 `keep_host_joint_line.trace`。\n" %
                 _trace_steps(mp.get("keep_host_joint_line") or {}))
    lines.append("- 负对照：把唯一魔弹宿主用掉后，手牌仍持有魔弹陷阱但引擎"
                 "不再提供手牌发动；不存在“既把宿主当连接素材送墓、又继续把它"
                 "当作在场魔弹宿主”的结算。\n")
    lines.append("\n## 4. 场面选择研究（有魔弹怪兽在场时）\n")
    lines.append("| 选择 | 引擎证据/规则后果 | 资源代价 |")
    lines.append("|---|---|---|")
    lines.append("| 保留魔弹怪兽，使用手牌魔弹魔陷 | 探针：手牌陷阱被提供并可破坏"
                 "对方场上表侧卡，宿主留场 | 需要宿主占怪兽区；魔弹魔陷消耗手牌/"
                 "墓地/纵列 |")
    lines.append("| 把魔弹怪兽作为镇魂棺连接素材 | 探针：可正常连接召唤镇魂棺，但"
                 "唯一宿主离场后手牌魔弹陷阱不再可手发 | 消耗宿主本体，换取刻魔"
                 "链接展开；除非另有魔弹怪兽/魔弹连接怪兽留场 |")
    lines.append("| 先用魔弹效果，再让宿主离场 | 手发/触发必须在宿主仍在场时完成；"
                 "宿主离场后不能补发已失去权限的卡 | 先结算手牌陷阱/同列触发，"
                 "再交宿主作素材；顺序敏感 |")
    lines.append("| 先做刻魔再补魔弹 | 若宿主已被消耗且无其他魔弹怪兽，魔弹魔陷"
                 "不能再从手牌发动；需要预先保留宿主或先检索/特召魔弹 | 额外消耗"
                 "怪兽/检索资源 |")
    lines.append("| 用另一只光恶魔（如路里）给镇魂棺，保留魔弹宿主 | 联合探针"
                 "真实引擎成功：最终凯撒（素材锻冶师+灵镜姬）+ 魔弹宿主在场，"
                 "手牌魔弹陷阱仍可发动并破坏对方卡 | 需要额外光恶魔；刻魔终场多"
                 "占额外卡组位 |")
    lines.append("| 用刻魔重建宿主 | 刻魔自身不提供魔弹怪兽检索/复活；需依靠魔弹"
                 "本家检索、连接怪兽或下回合通常召唤；本报告未把该路线当作"
                 "已引擎验证终场 | 需额外卡位与资源 |")
    lines.append("\n## 5. 可获终场与资源成本（不赋人工分数）\n")
    lines.append("| 终场 | 可达能力（能力集合，不换汇） | 代价/限制 | 证据 |")
    lines.append("|---|---|---|---|")
    lines.append("| 纯魔弹宿主 | 在场魔弹怪兽 + 手发魔弹魔陷能力；同列触发 | "
                 "需保持魔弹怪兽在场；魔弹魔陷消耗手牌与纵列条件 | "
                 "`hand_activation_keep_host`、`musket_column` |")
    lines.append("| 刻魔轴终场 | 镇魂棺/锻冶师/灵镜姬/凯撒等 | 消耗光恶魔素材与"
                 "额外卡组位；可能消耗通召/手牌 | `necroquip_solver`、P0 |")
    lines.append("| 魔弹+刻魔联合 | 凯撒（灵镜姬+锻冶师素材）+ 留场魔弹宿主 + "
                 "手发魔弹阻抗 | 需要至少两只可分担角色的光恶魔（一只进刻魔，"
                 "一只留场）；额外卡组位与手牌资源增加 | `keep_host_joint_line` "
                 "真实引擎 |")
    lines.append("\n测试 YDK：\n")
    for k, d in (hd.get("decks") or {}).items():
        lines.append("- `%s`：主卡 40 张，额外 %d 张，非宿主填充 %d 张，路径 `%s`" %
                     (k, d.get("extra_count", 0), d.get("n_fillers", 0),
                      d.get("ydk")))
    P.write_text("MAGICAL_MUSKET_HOST.md", "\n".join(lines) + "\n")


def run():
    from experiments.circular_v2.r2512.sharing_report import write_sharing
    P.utf8_stdio()
    P.ensure()
    write_musket()
    write_sharing()
    return {"musket": str(P.OUT / "MAGICAL_MUSKET_HOST.md"),
            "sharing": str(P.OUT / "RESOURCE_SHARING_REPORT.md")}


if __name__ == "__main__":
    run()
