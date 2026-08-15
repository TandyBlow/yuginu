from model.card import get_trigger_condition, get_trigger_decl

"""_timing — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from database.card_db import TYPE_MONSTER
import re

from model.card import (
    Card,

)
from database.card_db import TYPE_LINK
from probability_tables import (
    TIMING_WINDOW, PROACTIVE_TRIGGERS, DEFAULT_PROACTIVE_CORRECTION, TRIGGER_CONSTRAINT,
    FLOAT_TRIGGER_PROB,
)
from utils import clamp


def _get_timing_window(meta, card: Card) -> float:
    """时机窗口乘数"""
    tc = get_trigger_condition(meta)
    tc_str = tc.name if hasattr(tc, 'name') else str(tc)
    _decl = get_trigger_decl(meta)

    # §2.4.0.3 OR复合触发检测：ON_DESTROYED_BY_OPPONENT + 战破/效破 OR 文本
    # "被对方怪兽的攻击或者对方的效果破坏" → 两个 owner 子类型取 OR 概率
    # 1-(1-0.35)×(1-0.25)=0.513；送墓是破坏后的必然结果（AND关系），不额外乘窗口折扣
    # Step A: OR 文本匹配由 parser 算好进 TriggerDecl.on_destroyed_combine_effect_battle
    _or_destroyed = False
    if tc_str == "ON_DESTROYED_BY_OPPONENT":
        _or_destroyed = _decl.on_destroyed_combine_effect_battle

    # §3.2.1 I FLOATING：离场触发效果使用专属细分概率 + 被动折扣
    # 触发条件为离场类 ON_* 时，按效果文本命中的具体离场方式替换通用窗口值。
    # 设计：不动 trigger_detector 输出（避免下游枚举名断裂），仅在此处细分概率。
    # 被动折扣：遗言产出原子 ×0.75（"场合"IF 宽松→×0.85），遗言"时"×0.6（L5242-5244）。
    # Step A: FLOAT 键值由 parser 算好进 TriggerDecl.float_leave_key，概率查表留在打分端
    _float_tcs = {
        "ON_DESTROYED", "ON_BATTLE_DESTROYED", "ON_EFFECT_DESTROYED",
        "ON_DESTROYED_BY_OPPONENT", "ON_DESTROYED_BY_OPPONENT_EFFECT",
        "ON_DESTROYED_BY_OPPONENT_BATTLE", "ON_DESTROYED_BY_OWN",
        "ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OPPONENT", "ON_SENT_TO_GY_BY_OWN",
        "ON_LEAVE_FIELD", "ON_LEFT_FIELD_BY_OPPONENT",
        "ON_BANISHED", "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_GY",
        "ON_BANISHED_FROM_HAND_GY", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_DECK",
        "ON_TRIBUTED", "ON_RETURNED_TO_HAND", "ON_RETURNED_TO_DECK",
        "ON_USED_AS_MATERIAL",
    }
    _float_applied = False
    if tc_str in _float_tcs and not _or_destroyed:
        _float_key = _decl.float_leave_key  # 空串=无命中（parser 已排除"才能发动"主动效果）
        if _float_key:
            _monster_prob, _st_prob = FLOAT_TRIGGER_PROB.get(_float_key, (None, None))
            if _monster_prob is None:
                pass  # 旧 break 语义：未命中概率表 → 不应用 FLOAT（全库不可达）
            else:
                if card.ctype & TYPE_MONSTER:
                    _float_prob = _monster_prob
                else:
                    _float_prob = _st_prob if _st_prob is not None else _monster_prob
                if _float_prob is not None:
                    base = _float_prob
                    # 被动折扣（框架 §3.2.1 I L5300-5301）：
                    # 场合(IF) 无卡时点 → 折扣系数 0.85（宽松被动折扣，已含被动折扣）
                    # 时(WHEN) 卡时点风险 → ×0.6（时机）×0.75（被动）= ×0.45
                    _tw = meta.timing_word.name if hasattr(meta.timing_word, 'name') else ''
                    if _tw == "IF":
                        base *= 0.85
                    elif _tw == "WHEN":
                        base *= 0.6 * 0.75
                    else:
                        base *= 0.75
                    _float_applied = True

    if not _float_applied:
        if _or_destroyed:
            base = 1 - (1 - 0.35) * (1 - 0.25)  # §2.4.0.3: 0.513
        else:
            base = TIMING_WINDOW.get(tc_str, 0.50)
    # §2.4.0.2: ON_TARGETED 子类型 timing_window 覆写
    if tc_str == "ON_TARGETED" and get_trigger_decl(meta).on_targeted_sub_type:
        sub_tw_key = f"ON_TARGETED_{get_trigger_decl(meta).on_targeted_sub_type}"
        if sub_tw_key in TIMING_WINDOW:
            base = TIMING_WINDOW[sub_tw_key]
    # P45-FIX: 双方主要阶段timing_window精细化——区分自己/对方/任意主要阶段
    # Step A: 范围由 parser 算好进 TriggerDecl.main_phase_scope（BOTH/OPPONENT/OWN）
    if tc_str == "ON_MAIN_PHASE":
        _scope = _decl.main_phase_scope
        if _scope == "BOTH":
            base = 1.0  # 任意/双方主要阶段→无窗口限制
        elif _scope == "OPPONENT":
            base = 0.5  # 仅对方主要阶段→窗口仅一半回合
        elif _scope == "OWN":
            base = 0.9  # 仅自己主要阶段→窗口略窄
    # §3.3 ON_CHAIN dynamic: "连锁X以上" = 0.7 - 0.1×(X-2)，X≥2，下限0.05
    # 连锁2以上=0.7 / 连锁3以上=0.6 / 连锁4以上=0.5 / 连锁5以上=0.4
    # Step A: 阈值由 parser 算好进 TriggerDecl.chain_link_above（默认2）
    if tc_str == "ON_CHAIN":
        chain_num = _decl.chain_link_above or 2
        base = max(0.05, 0.7 - 0.1 * (chain_num - 2))
    # §2.4.1/P43-ISSUE-1: CompoundTrigger复合概率直接替代标准timing_window
    # compound_timing_window = min(primary_trigger_prob, secondary_survival_prob)
    # 必须在proactive/constraint调整之前执行，因为compound值替代的是§3.3的标准窗口值
    if get_trigger_decl(meta).compound_trigger:
        from probability_tables import PHASE_SURVIVAL
        # §2.4.1/P43-ISSUE-1: CompoundTrigger复合概率
        # compound_timing_window = min(primary_trigger_prob, secondary_survival_prob)
        # primary_trigger 可能是:
        #   - TIMING_WINDOW 已有键 (如 "ON_SYNCHRO_SUMMON")
        #   - 中文被动事件字符串 (如 "被送去墓地", "被破坏", "被除外")
        #   - 自身召唤事件 (如 "ON_SELF_SUMMONED")
        _primary_map = {
            '被送去墓地': 'ON_SENT_TO_GY', '被破坏': 'ON_DESTROYED',
            '被除外': 'ON_BANISHED', '被解放': 'ON_TRIBUTED',
            '被特殊召唤': 'ON_SPECIAL_SUMMON',
        }
        pt = get_trigger_decl(meta).compound_trigger.primary_trigger
        if pt in _primary_map:
            primary_prob = TIMING_WINDOW.get(_primary_map[pt], 0.50)
        elif pt in TIMING_WINDOW:
            primary_prob = TIMING_WINDOW[pt]
        elif pt in ('ON_SELF_SUMMONED', 'ON_SELF_SUMMONED_OR_FLIPPED',
                     'ON_SELF_SUMMONED_OR_SS', 'ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS'):
            primary_prob = 1.0  # 自身召唤是确定性事件
        else:
            primary_prob = base  # fallback: use trigger_condition's own window
        phase = get_trigger_decl(meta).compound_trigger.secondary_constraint
        survival = PHASE_SURVIVAL.get(phase, 0.70)
        # P41-9: survival_VUL联动——VUL越低存活越难
        atk = card.catk or 1500
        if atk >= 3000: vul_est = 9.5
        elif atk >= 2500: vul_est = 9.0
        elif atk >= 2000: vul_est = 8.0
        elif atk >= 1500: vul_est = 7.0
        else: vul_est = 5.5
        survival *= (vul_est / 10.0)
        # P41-9: 高ATK怪兽→战破概率降低→存活修正向上调整
        if card.catk and card.catk >= 2500 and not (card.ctype & TYPE_LINK):
            atk_survival_bonus = min(0.15, (card.catk - 2500) / 3000 * 0.15)
            survival = min(1.0, survival + atk_survival_bonus)
        base = min(primary_prob, survival) * 0.85  # 瓶颈原则 + 复合约束惩罚
    # FLOAT 命中后跳过 proactive 修正：遗言概率表已含触发概率，
    # proactive（主动产出破坏的加成）与遗言被动触发语义正交，双重放大会抵消细分价值。
    if tc_str in PROACTIVE_TRIGGERS and not _float_applied:
        base *= PROACTIVE_TRIGGERS.get(tc_str, DEFAULT_PROACTIVE_CORRECTION)
    if get_trigger_decl(meta).trigger_constraint:
        ct = get_trigger_decl(meta).trigger_constraint.constraint_type
        # P43新增·GAP-1: TRIGGER_SOURCE_SCOPE 使用 scope quality_multiplier（不用通用惩罚）
        if ct == "TRIGGER_SOURCE_SCOPE" and get_trigger_decl(meta).trigger_constraint.scope:
            from probability_tables import QUALITY
            s = get_trigger_decl(meta).trigger_constraint.scope
            st = s.scope_type if hasattr(s, 'scope_type') else ""
            sv = s.value if hasattr(s, 'value') and s.value else ""
            lookup_key = st
            composite_key = f"{st}_{sv}" if sv else ""
            if composite_key and composite_key in QUALITY:
                lookup_key = composite_key
            base *= QUALITY.get(lookup_key, 0.85)
        elif ct == "AFTER_CHAIN_LINK" and tc_str == "ON_CHAIN":
            pass  # ON_CHAIN 已通过 0.7-0.1×(X-2) 公式处理连锁折扣，避免重复
        elif ct in TRIGGER_CONSTRAINT:
            base *= TRIGGER_CONSTRAINT[ct]
        else:
            base *= TRIGGER_CONSTRAINT.get("GENERIC_TRIGGER_CONSTRAINT", 0.85)
        # §2.4.2: trigger_source_self_excluded — 触发源中排除自身，×0.92
        if get_trigger_decl(meta).trigger_constraint.trigger_source_self_excluded:
            base *= 0.92
    # §4.3 BATTLE_OPPONENT_ATK_RANGE 双惩罚说明: 自身参战怪兽 → ×0.9
    if get_trigger_decl(meta).trigger_constraint and get_trigger_decl(meta).trigger_constraint.constraint_type == "BATTLE_OPPONENT_ATK_RANGE":
        # BATTLE_OPPONENT_ATK_RANGE 隐含 card 自身是参战怪兽
        battle_tcs = {"ON_ATTACK_DECLARED", "ON_DAMAGE_STEP", "ON_DAMAGE_STEP_START",
                      "ON_DAMAGE_STEP_CALC", "ON_DAMAGE_STEP_AFTER", "ON_DAMAGE_STEP_END"}
        if tc_str in battle_tcs:
            base *= 0.9
    # P18修复: 召唤触发自身约束——只有当"这张卡"出现在召唤触发条件中（即此卡自身被召唤时）才应用×0.65折扣
    # 若"这张卡"仅出现在效果部分（如从墓地特殊召唤自身），则不应应用此折扣（卡19605133）
    summon_tcs = {"ON_SUMMON", "ON_NORMAL_SUMMON", "ON_SYNCHRO_SUMMON", "ON_FUSION_SUMMON",
                  "ON_XYZ_SUMMON", "ON_LINK_SUMMON", "ON_RITUAL_SUMMON", "ON_SPECIAL_SUMMON"}
    if tc_str in summon_tcs:
        _full_text = (meta.condition_text or "") + " " + (meta.effect_text or "")
        if re.search(r'这张卡(?:的)?[^。，\n]{0,10}(?:同调|融合|超量|链接|连接|仪式|通常|特殊)?召唤成功', _full_text):
            base *= 0.65  # 自身约束折扣
    if get_trigger_decl(meta).alternative_trigger:
        alt_window = 1.0
        for opt in get_trigger_decl(meta).alternative_trigger.triggers:
            p = opt.timing_window if hasattr(opt, "timing_window") else opt.get("timing_window", 0.3)
            alt_window *= (1.0 - p)
        base = 1.0 - alt_window
    return clamp(base, 0.05, 1.0)
