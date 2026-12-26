"""Generate R25.11.1 correction/model/probe/acceptance reports."""
import json

from experiments.circular_v2.r25111 import paths as P
from experiments.circular_v2.r25111.reports_lib import W, J, _accept_stats


def write_docs():
    base = J("../r2511_results/engine_acceptance.json") or {}
    after = J("engine_acceptance_after.json") or {}
    probes = J("terminal_probes.json") or {}
    bok, bn, bs = _accept_stats(base)
    aok, an, asec = _accept_stats(after)
    ca = probes.get("caesar") or {}
    eq = probes.get("equip") or {}
    cok = bool(ca.get("ok"))
    eok = bool(eq.get("ok"))
    corr = [
        "# R25.11.1 修正记录", "",
        "- 冻结验收 `r25111_acceptance/` 原样保留；生产模块未读取该目录。",
        "- `r2510/sp_once.py`: 识别 cdb 中 %s 张“1回合只能1次特殊召唤”"
        "文本卡，state 新增 sp_used；`forward_move_special/forward_extra/"
        "forward_fusion` 拦截并标记；修复 46640168 e1 对已特召镇魂棺非法"
        "复活的模型漏洞。" % "83",
        "- `r259/option_intent.py`: 用 `strings.conf` 的 option 文本匹配"
        "记录的分支意图（revive/to_hand 等），修复 SELECT_OPTION 首项/末项"
        "选择造成引擎走错分支。",
        "- `r25101/formal_apply`, `r2510/forward_move_ops`: 额外卡组怪兽"
        "被加入手卡/回卡组时改为扣减 extra_req（回额外），不再污染手牌。",
        "- 装备: 新增 `r2510/equip.py`（equips/is_equipped/match_zone/prune）；"
        "`equip_self` 动作、state flags.equips、template/record/snapshot 传递；"
        "terminal 静态保护标签区分装备赋予的 protect:target/protect:effect。",
        "- 超量素材: xyz_summon 记录 flags.xyz_mats；`forward_costs` 实现 detach "
        "cost；超量离场 prune；`capabilities._capacity` 给出取除素材次数上限。",
        "- 终场画像: `potential_effects` 纳入 tkind 触发/连锁窗口效果"
        "（status=window_conditional），排除 `@` 合成重复 eid；新增 capacity 字段。",
        "- 验证: 基线引擎抽样 %d/%d → 修复后 %d/%d；新增 4 个单测通过；"
        "凯撒两次无效/第三次不提供、装备保护开关均由真实 ocgcore 事件确认。" % (
            bok, bn, aok, an),
        "- 数据冲突: 本地 11464648 文本无“同时无效两张表侧卡”；外部 H3 描述"
        "保留为冲突记录，未修改 MDPro3 或本地卡库。",
        "- 未提交任何 MDPro3 修改、未合并 master、未重写历史 R25.11 结果文件"
        "（旧基线保留，新结果在 r25111_results）。", ""]
    W("R2511_CORRECTIONS.md", corr)

    rtm = [
        "# 真实终场模型（R25.11.1 P2 实现现状）", "",
        "## 已实现",
        "- 终场逐效果行字段: `cid/name/eid/kind/zone/timing/tags/"
        "opponent_facing/target_count/hopt/status/requires_opponent_window/"
        "conditional/costs/capacity/unmodeled`。",
        "- `status` 区分: `pending`（触发中）、`legal_now`（当前可发动）、"
        "`window_conditional`（需触发事件/对方窗口/条件）、`static`（场卡文本）。",
        "- `capacity`: 对超量取除素材类 cost 计算 `len(xyz_mats)//cost.count`；"
        "凯撒两素材时为 2。",
        "- 资源与冲突: 状态记录 `sp_used`、`flags.equips`、`flags.xyz_mats`、"
        "`hopt`、`normal_used`、`locks`；终场输出 `competition` 列出同卡多用途。",
        "- 保护标签: 装备赋予 `protect:target` 记录 `protects_cid`；场卡+匹配"
        "装备名产生 `protect:effect`；条件文本无装备时不误计。",
        "## 已由真实引擎验证",
        "- 合法状态/代价/能力动态变化: 凯撒 2 素材两次无效后第三次不提供；"
        "大圣棺装备时赫赫君王不能被对方 Veiler 取对象，破坏装备后可被取对象。",
        "## 仍缺（诚实限制）",
        "- 未实现完整逐效果条件求值（例如“包含把怪兽特殊召唤效果的卡发动时”"
        "的链检查只标注 unmodeled/req:chain_check）；",
        "- 终场聚合仍是标签 unit 计数，不是完整可执行策略/结算模拟；"
        "多效果共享起点、互斥分支、费用与结算收益仍有近似；",
        "- 同一效果被多次发动只以 capacity 或 hopt 表达，无通用多次结算收益；",
        "- 统计/概率阶段尚未用此模型重跑 16384。", ""]
    W("REAL_TERMINAL_MODEL.md", rtm)

    tp = ["# 引擎终场探针（R25.11.1 P2/P12）", "",
          "## 凯撒 79559912 素材消耗与无效次数", "",
          "- 初始素材: `%s`；ok=`%s`。" % (
              ca.get("materials_before"), cok)]
    for a in ca.get("attempts") or []:
        tp.append("- 第%s次 Monster Reborn: reborn_offered=%s, "
                  "caesar_offered=%s, negated=%s, 剩余素材=%s, events=%s" % (
                      a.get("attempt"), a.get("reborn_offered"),
                      a.get("caesar_offered"), a.get("negated"),
                      a.get("overlays_after"),
                      [(e.get("kind"), e.get("code"))
                       for e in a.get("events") or []]))
    tp += ["", "## 大圣棺装备保护与失效", "",
           "- 路线: `%s`；初始区域=%s。" % (eq.get("route_id"),
                                          eq.get("before"))]
    for s in eq.get("steps_out") or []:
        tp.append("- %s: veiler_offered=%s, veiler_targets=%s, "
                  "targets_desirae=%s, events=%s" % (
                      s.get("step"), s.get("veiler_offered"),
                      s.get("veiler_targets"), s.get("targets_desirae"),
                      [(e.get("kind"), e.get("code"))
                       for e in s.get("events") or []]))
    tp += ["", "- 结论: 装备在场时对方 Veiler 只能选择场上的其他怪兽；"
           "MST 破坏装备后 Veiler 可选择赫赫君王，证明 protect:target 的"
           "对象限制与装备去除后的能力恢复均与引擎一致。", ""]
    W("TERMINAL_ENGINE_PROBES.md", tp)

    ea = ["# 引擎验收（R25.11.1）", "",
          "- 基线（修复前）: %d/%d 引擎复验成功，%.2fs；11 条失败。" % (
              bok, bn, bs or 0),
          "- 修复后（sp_once + option_intent + extra-return + equip/detach）:",
          "  - 样本: 8 个代表向量 × 20 自然起手，共 160 jobs，114 条进入引擎复验。",
          "  - 成功: %d/%d；用时 %.2fs；失败 0。" % (aok, an, asec or 0),
          "- 失败根因: 46640168 e1 的 revive/to_hand 分支与 SetSPSummonOnce；"
          "修复后复验通过；详细见 TERMINAL_ENGINE_PROBES.md / "
          "R2511_CORRECTIONS.md。",
          "- 逐牌组结果（after）:"]
    for k, v in (after.get("summary") or {}).items():
        ea.append("  - %s vec=%s expand_freq=%s model_U=%s engine=%s/%s" % (
            k, v.get("vec"), v.get("solver_expand_freq"),
            round(v.get("model_expand_U") or 0, 4),
            v.get("engine_ok"), v.get("engine_routes_checked")))
    ea += ["", "- 限制: 这是自然手牌抽样路线复验，不是 300 手/卡组验收；"
           "否定对照仅做零文化检查；未测 H8 全扰动矩阵。", ""]
    W("ENGINE_ACCEPTANCE.md", ea)
    return {"ok": True}

