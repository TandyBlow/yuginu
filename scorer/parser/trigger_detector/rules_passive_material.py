"""rules_passive_material — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_rule, TriggerRule

@register_rule("PASSIVE素材赋予效果", 2)  # 电阻水黾等
def _rule_passive_material_grant(rule, text, card):
    """「这张卡的攻击力·守备力上升1000」（素材赋予效果的●子项）→PASSIVE
    P61-FIX-1: 扩展支持带编号前缀（如"②：这张卡的攻击力上升..."）和
    动态计算值（如"这张卡的攻击力上升...数量×1000"）。
    """
    # Fixed number: 这张卡的攻击力上升1000 (may have optional condition clause between prefix and "这张卡的")
    # e.g., "②：自己场上有「真六武众-阴鬼」以外的「六武众」怪兽存在的场合，这张卡的攻击力上升1500。"
    # P??-FIX: 允许「原本的」等修饰词介于「这张卡的」和「攻击力/守备力」之间
    # e.g., "②：这张卡的原本的攻击力·守备力变成这张卡的超量素材数量×1000。"
    # P??-FIX: 允许「在自己回合内」等修饰词介于攻击力和动词之间
    # e.g., "②：这张卡的攻击力在自己回合内上升对方场上的怪兽数量×300。"
    # P??-FIX: 允许「这张卡」无「的」变体（如「这张卡所连接区的怪兽的攻击力·守备力下降800」）
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)[^。\n]{0,40}?(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # Computed value: 这张卡的攻击力上升...数量×1000 (may have intervening condition)
    # P??-FIX: 允许逗号分隔的从句介于攻击力和动词之间（如"攻击力，在对方回合内是守备力，上升"）
    # e.g., "①：这张卡在自己回合内是攻击力，在对方回合内是守备力，上升双方的额外卡组的数量差×200。"
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)[^。\n]{0,40}?(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # Reference value: based on original ATK/DEF of linked/referenced monster
    # e.g., "①：这张卡的攻击力上升这张卡所连接区的「幻变骚灵」怪兽的原本攻击力数值。"
    # (may have intervening condition)
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)[^。\n]{0,40}?(?:上升|下降|变成|为).*(?:(?:原本)?(?:攻击力|守备力)(?:数值)?)', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # 对方场上怪兽的ATK/DEF永续数值变化（如"①：对方场上的怪兽的攻击力下降500"）
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*)对方场上的怪兽的(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # P??-FIX: 对方场上怪兽的ATK/DEF永续数值变化——计算值变体（如"对方场上的怪兽的攻击力下降这张卡的超量素材数量×100"）
    # 使用.*?允许前缀与被修饰词之间存在间隔成分（如"②：让自己场上的...对方场上的..."中的"让"）
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?对方场上的怪兽的(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # P??-FIX: 对方场上怪兽的ATK/DEF永续数值变化——参考值变体（如"①：对方场上的怪兽的攻击力下降作为这张卡的融合素材的怪兽的原本攻击力的合计数值"）
    # 匹配不含固定数字或乘法、而是引用其他卡牌原本攻击力/守备力合计值的模式
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?对方场上的怪兽的(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为).*?(?:原本|合计)', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # 场上全体怪兽的ATK/DEF永续数值变化（如"①：场上的地属性怪兽的攻击力·守备力上升500"）
    # P??-FIX: 支持条件从句前缀——如「当自己场上的「电池人-单二型」全部攻击表示的场合：每有1只「电池人-单二型」，自己场上的全部机械族怪兽攻击力上升500」
    # 使用.*?允许条件从句（当...的场合等）在 stat 提升描述之前出现
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:场上|自己场上)[^，。\n]{0,30}?的[^，。\n]{0,30}(?:怪兽)?的?(?:攻击力|守备力|攻击力·守备力)[^。\n]{0,40}?(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 场上/自己场上怪兽的ATK/DEF永续数值变化——计算值变体（如"自己场上的怪兽的攻击力上升并让对方场上的怪兽的攻击力下降这张卡的超量素材数量×100"）
    # 使用.*?允许前缀与被修饰词之间存在间隔成分（如"②：让自己场上的..."中的"让"）
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:场上|自己场上)[^，。\n]{0,30}?的[^，。\n]{0,30}(?:怪兽)?的?(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # 装备怪兽的ATK/DEF永续数值变化（如"②：有这张卡装备的怪兽的攻击力·守备力上升...×400"）
    # 冰水艇 霓石海神盔虾等：装备卡状态下的永续攻守加成
    # P??-FIX: 扩展支持「把」前缀变体（如「章鲛」的「把这张卡装备的怪兽攻击力变成0」）和省略「的」的情况
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*)(?:(?:用这个效果)?(?:(?:把|有)))?(?:装备怪兽|这张卡装备的怪兽)(?:的)?[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*)(?:(?:用这个效果)?(?:(?:把|有)))?(?:装备怪兽|这张卡装备的怪兽)(?:的)?[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    # PASSIVE: 条件节+隐含主语攻击力/守备力数值变化
    # 如卡7019529'空中的昆虫兵':'攻击风属性的怪兽时，伤害阶段时攻击力上升1000'
    # 条件句(攻击/战斗...时/场合)后紧跟攻击力/守备力上升/下降→隐含'这张卡'主语
    # 注意：第二段[^。\n]允许逗号分隔条件从句和效果内容
    if re.search(r'(?:攻击|战斗)[^。\n]{0,40}(?:时|的场合)[^。\n]{0,60}(?:攻击力|守备力|攻击力·守备力)[^。\n]{0,20}(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # PXX-FIX: 等级/阶级的永续数值变化——
    # "②：这张卡的等级上升自己场上的「幻兽机衍生物」的等级的合计数值。" (卡67922702)
    # Fixed value: 等级变成4星 / 等级上升2
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,15}?(?:等级|阶级)[^。\n]{0,40}?(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # Reference/computed value: 等级上升...等级的合计数值
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,15}?(?:等级|阶级)[^。\n]{0,40}?(?:上升|下降|变成|为).*(?:等级|阶级)(?:的)?(?:合计)?(?:数值)?', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # Multiplication computed value: 等级上升...数量×100
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,15}?(?:等级|阶级)[^。\n]{0,40}?(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # 对方场上/场上怪兽的等级/阶级永续数值变化
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:对方|场上)的[^，。\n]{0,30}(?:怪兽)?的?(?:等级|阶级)(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # P??-FIX: 公式型ATK/DEF定义——"攻击力·守备力是...的数值"模式（如寄生体 壁虱 87978805）
    # 使用"是...的数值"而非"上升/下降/变成/为"的公式型ATK/DEF定义效果
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,15}?(?:攻击力[·・].{0,3}守备力|攻击力|守备力)[^，。\n]{0,20}?是.{0,80}的数值', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    # P??-FIX: 泛用描述型计算值——「上升/下降/变成/为...数值」模式
    # 动态计算值由描述性短语给出（非固定数字、非乘法公式、非引用型），如
    # 「攻击力上升双方基本分差的数值」（让步小快马97637162 ②）
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个|这只|那只)[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)[^。\n]{0,40}?(?:上升|下降|变成|为)[^，。\n\d][^，。\n]*?(?:的)?数值', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE条件除外(素材)", 2)  # P??-FIX: 娱乐伙伴 异色眼同调士
def _rule_passive_material_banish(rule, text, card):
    """自身素材除外效果——被用作同调·融合等召唤材料时自身除外
    例：娱乐伙伴 异色眼同调士(82224646)：「从额外卡组特殊召唤的这张卡被同调召唤使用的场合除外。」
    """
    if re.search(r'被[^，。\n]{0,20}(?:同调|融合|超量|链接|连接|仪式)召唤?(?:使用|作为素材)的场合', text):
        if not re.search(r'才能发动|可以发动', text):
            return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    return None
