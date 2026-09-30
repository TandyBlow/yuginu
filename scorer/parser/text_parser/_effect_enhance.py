"""_effect_enhance — OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
PASSIVE zone, triggered_passive, ON_OTHER_CARD_ACTIVATE, ON_TARGETED, final guard"""
import re
from typing import Optional
from model.card import (
    Card, EffectMeta, TriggerCondition,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    CostAtom, ScopeCondition,
)
T = TriggerCondition

# 2026-08-16 阶段B: 触发内容约束——被 _filter_psct_notes 当附注剥离的 ●子弹
# （"●从卡组把卡加入手卡的效果"等，是触发条件"包含以下其中任意种效果"引用的内容规格）。
# 从 card.cdesc（未剥离原文）恢复，parse 成 content_filters。
_PSCT_BULLET_RE = re.compile(
    r'^●?(从卡组|从墓地|从手卡|从额外卡组|把场上|把墓地|把额外卡组)(.{0,30})的效果[。]?\s*$',
    re.MULTILINE)
_SOURCE_MAP = {'从卡组': 'DECK', '从墓地': 'GY', '从手卡': 'HAND',
               '从额外卡组': 'EXTRA_DECK', '把场上': 'FIELD', '把墓地': 'GY', '把额外卡组': 'EXTRA_DECK'}


def _extract_content_filters(cdesc: str) -> list[dict]:
    """从卡原文的 ●子弹 提取被响应效果的内容约束（触发三元组·内容scope）。"""
    filters = []
    for m in _PSCT_BULLET_RE.finditer(cdesc):
        src = _SOURCE_MAP.get(m.group(1), m.group(1))
        body = m.group(2)
        f: dict = {'source': src}
        if '加入手卡' in body or ('加入' in body and '手卡' in body):
            f['action'] = 'SEARCH'; f['dest'] = 'HAND'
        elif '特殊召唤' in body:
            f['action'] = 'SS'
        elif '送去墓地' in body:
            f['action'] = 'MILL'; f['dest'] = 'GY'
        elif '除外' in body:
            f['action'] = 'BANISH'
        elif '破坏' in body:
            f['action'] = 'DESTROY'
        else:
            f['action'] = 'OTHER'
        f['value'] = 0.5  # 阶段B+: 内容轴项值（打分链读原子，非写死）
        filters.append(f)
    return filters


def _apply_effect_enhancements(eff: EffectMeta, card: Card, text: str, eid: int) -> Optional[EffectMeta]:
    """Apply final enhancements and guards. Returns eff if the effect should be kept,
    or None if it should be discarded (final guard)."""

    # §2.6 规则12: OptionalAlternativeActivationCost（P46新增·GAP-6修复）
    # 检测两种发动模式：(A) 免费发动(baseline); (B) 支付追加cost发动(enhanced)
    # 最终ICP = max(baseline_icp, enhanced_icp - cost_penalty)
    m = re.search(r'(?:这张卡|此卡)也能(.{0,40}(?:解放|送去墓地|除外))来发动', text)
    if not m:
        m = re.search(r'也能通过(.{0,20})来发动', text)
    if m:
        cost_text_raw = m.group(1).strip()
        if '解放' in cost_text_raw:
            cost_penalty = 2.0
            cost_type = 'COST_TRIBUTE'
        elif '除外' in cost_text_raw:
            cost_penalty = 1.5
            cost_type = 'COST_BANISH'
        else:
            cost_penalty = 1.0
            cost_type = 'COST_SEND_TO_GY'
        # 解析enhancement_type：如果是CHOOSE_ONE模式，标记为CHOOSE_ONE_UPGRADE
        enh_type = 'EFFECT_BOOST'
        if re.search(r'(?:选择|选).*(?:两方|双方|全部|适用)', text):
            enh_type = 'CHOOSE_ONE_UPGRADE'
        eff.optional_alt_cost = OptionalAlternativeActivationCost(
            cost_text=cost_text_raw,
            cost_atoms=[CostAtom(type=cost_type, quantity=1)],
            enhancement_effect_id=eff.id,
            enhancement_type=enh_type,
            baseline_icp=0.0,  # 由ICP计算阶段填充
            enhanced_icp=0.0,  # 由ICP计算阶段填充
            cost_penalty=cost_penalty,
        )
        # baseline路径：已计算的eff.atoms即为免费路径原子
        # enhanced路径：若为CHOOSE_ONE_UPGRADE，各bullet无需取max，可直接求和
        # 具体ICP计算在scoring/icp.py中处理

    # §2.6 规则13: ConditionalChoiceUpgrade（P46新增·GAP-3修复）
    # CHOOSE_ONE的选择数可在满足条件时升级（从"选1个"→"选两方"/"选全部"）
    # 增强路径 ICP = Σ(各bullet ICP) - condition_cost + enhanced_flexibility_bonus(+0.5)
    m = re.search(r'(?:(把.{0,20}(?:解放|送去墓地|除外)来|支付.{0,20}来)).{0,20}(?:发动|把这张卡发动)的场合.{0,10}可以选(两方|双方|全部|(\d+)方)(?:适用|发动)', text)
    if m:
        cond_desc = m.group(1).strip() if m.group(1) else ''
        upgraded = 2 if m.group(2) == '' or m.group(2) is None else int(m.group(2))
        # 检测condition对应的cost类型
        cond_cost = 'COST_TRIBUTE'
        if '支付' in cond_desc:
            cond_cost = 'COST_LP'
        elif '除外' in cond_desc:
            cond_cost = 'COST_BANISH'
        elif '送去墓地' in cond_desc:
            cond_cost = 'COST_SEND_TO_GY'
        eff.conditional_choice_upgrade = ConditionalChoiceUpgrade(
            condition=cond_desc,
            condition_cost=cond_cost,
            upgraded_count=upgraded,
            baseline_count=1,
        )

    # PASSIVE zone限定
    if eff._trigger_condition == T.PASSIVE:
        if re.search(r'在怪兽(?:卡)?区域存在', text):
            from model.card import TriggerConstraint as TC
            eff._trigger_constraint = TC(constraint_type="SELF_IN_MONSTER_ZONE")
            eff.passive_zone = "MONSTER_ZONE"
        if re.search(r'在(?:魔法·陷阱|魔陷)(?:卡)?区域存在', text):
            eff.passive_zone = "SPELL_TRAP_ZONE"

    # P26: triggered_passive——"一次性触发→持续生效"复合模式
    # 适用于PASSIVE(永续效果中的触发描述)和ON_FLIP(反转+持续描述)等复合情况
    if eff._trigger_condition in (T.PASSIVE, T.ON_FLIP):
        if re.search(r'(?:反转|被破坏|送去墓地|被除外).{0,30}(?:只要|限).{0,20}(?:存在|在场)', text):
            eff.triggered_passive = True
        # ON_FLIP专用："反转："格式后接持续描述（永续/只要等）
        if eff._trigger_condition == T.ON_FLIP:
            if re.search(r'永续|只要.{0,20}存在', text):
                eff.triggered_passive = True

    # ON_OTHER_CARD_ACTIVATE sub_type推断
    if eff._trigger_condition == T.ON_OTHER_CARD_ACTIVATE:
        sub_type_ct = None
        # P??-FIX: 旧 elif 只取第一个匹配类型，且硬编码 OPPONENT_——灰流丽
        # "魔法·陷阱·怪兽的效果发动时"（可无效自己·对方效果）被误判为 OPPONENT_MONSTER，
        # 触发 syn TI 的 OPPONENT_COOPERATION 折扣。复合类型→不窄化；单类型仅"对方"主语才 OPPONENT_*。
        if re.search(r'魔法[·＆&]陷阱|怪兽[·＆&]魔法|怪兽[·＆&]陷阱', text):
            sub_type_ct = None
        elif '对方' in text:
            if re.search(r'(?:怪兽的效果|怪兽效果)', text):
                sub_type_ct = "OPPONENT_MONSTER_EFFECT_ACTIVATION"
            elif re.search(r'魔法卡', text):
                sub_type_ct = "OPPONENT_SPELL_ACTIVATION"
            elif re.search(r'陷阱卡', text):
                sub_type_ct = "OPPONENT_TRAP_ACTIVATION"
        if sub_type_ct:
            if eff._trigger_constraint is None:
                from model.card import TriggerConstraint as TC
                eff._trigger_constraint = TC(constraint_type=sub_type_ct)
            elif eff._trigger_constraint.constraint_type in ("FIELD_CONDITION", "FIELD_CONDITION_CARDTYPE_COUNT"):
                eff._trigger_constraint.scope = ScopeCondition(scope_type="TRIGGER_SUBTYPE", value=sub_type_ct)
        # 2026-08-16 阶段B: 触发三元组——响应对象卡类型 × 内容scope × 玩家侧
        # 灰流丽"魔法·陷阱·怪兽的效果发动时"（可无效自己·对方效果）→ ['SPELL','TRAP','MONSTER'] × ANY
        eff._player_side = 'OPPONENT' if '对方' in text else ('BOTH' if ('自己·对方' in text or '双方' in text) else 'ANY')
        _types = []
        if re.search(r'魔法(?:[·＆&]|卡|的)', text):
            _types.append('SPELL')
        if re.search(r'陷阱(?:[·＆&]|卡|的)', text):
            _types.append('TRAP')
        if re.search(r'(?:怪兽(?:的)?效果|怪兽效果|效果怪兽)', text):
            _types.append('MONSTER')
        if _types:
            eff._response_target_types = [{'type': t, 'value': 0.5} for t in dict.fromkeys(_types)]
        # 内容约束：条件引用"以下"bullet（触发规格）时从 cdesc 恢复被剥离的 ●子弹
        if card is not None and ('包含以下' in text or '以下其中' in text):
            _cf = _extract_content_filters(card.cdesc or '')
            if _cf:
                eff._content_filters = _cf

    # §2.4.0.2: ON_TARGETED 子类型拆分
    if eff._trigger_condition == T.ON_TARGETED:
        if re.search(r'成为攻击[·.．]?效果的对象|成为攻击或效果的对象|被选择为攻击[·.．]?效果的对象', text):
            eff._on_targeted_sub_type = "BOTH"
        elif re.search(r'成为攻击的对象|被选择为攻击对象', text):
            eff._on_targeted_sub_type = "ATTACK_TARGET"
        elif re.search(r'成为效果的对象|被选择为效果的对象', text):
            eff._on_targeted_sub_type = "EFFECT_TARGET"

    # 当 trigger=UNKNOWN/RITUAL_CONDITION 且无原子/无cost时，
    # 仅在效果文本极短（<=15字符，合理推断为残余无意义文本）时才丢弃。
    # 旧式卡片可能使用非标准措辞导致无原子匹配但确有效果，不应静默丢弃。
    # 2026-08-13 迁移：删 SUMMON_RULE（已为声明原子，不再生成 row1 效果）。
    if eff._trigger_condition in (TriggerCondition.UNKNOWN, TriggerCondition.RITUAL_CONDITION) and not eff.atoms and not eff.costs:
        if len(text.strip()) <= 15:
            return None

    # 2026-08-16 阶段B+: 条件轴值附着（打分链读 trigger 原子 payload，值来自原子）
    from ._condition_values import EVENT_VALUES, CONSTRAINT_VALUES, PLAYER_VALUES
    eff._event_value = EVENT_VALUES.get(eff._trigger_condition.name if eff._trigger_condition else '', 1.0)
    eff._constraint_value = CONSTRAINT_VALUES.get(eff._trigger_constraint.constraint_type, 1.0) if eff._trigger_constraint else 1.0
    eff._player_value = PLAYER_VALUES.get(eff._player_side or 'ANY', 1.0)
    return eff
