"""
parser/trigger_detector.py — 触发条件检测（规则注册表模式）
每个 TriggerRule 包含名称、优先级、匹配函数和结果 TriggerCondition。
规则按优先级升序执行，首个匹配的规则胜出。
"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field

from model.card import (
    Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC,
    FrequencyRestriction, TimingWord, TargetType,
    TriggerConstraint, CompoundTrigger, AlternativeTrigger,
    TriggerOption, TriggerRelation, ScopeCondition,
)

T = TC  # shorthand


# ===== Quick Effect检测模式集（P42-CR-2） =====
QUICK_EFFECT_PATTERNS = [
    r'对方回合也能发动',
    r'自己·对方回合',
    r'双方回合',
    r'任一方的回合',
    r'在自己或对方回合',
    r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动',
]


# ===== 规则注册表 =====

@dataclass
class TriggerRule:
    """触发条件检测规则"""
    name: str
    priority: int
    match: Callable[['TriggerRule', str, Card], Optional[TC]]


_TRIGGER_RULES: list[TriggerRule] = []


def register_rule(name: str, priority: int) -> Callable:
    """装饰器：注册触发条件检测规则"""
    def decorator(fn):
        _TRIGGER_RULES.append(TriggerRule(name=name, priority=priority, match=fn))
        return fn
    return decorator


def _sorted_rules() -> list[TriggerRule]:
    """按优先级排序的规则列表"""
    _TRIGGER_RULES.sort(key=lambda r: r.priority)
    return _TRIGGER_RULES


# ===== 规则实现 =====

@register_rule("PASSIVE_META_GRANT", 2)  # P54-FIX-7
def _rule_passive_meta_grant(rule, text, card):
    """检测赋予他者属性的PASSIVE效果
    "自己场上的[scope]怪兽发动的效果变成[属性]"
    "自己墓地的[scope]怪兽发动的效果变成[属性]"
    """
    if re.search(r'(?:自己场上|自己墓地)的.{0,30}怪兽发动的效果变成', text):
        return TC.PASSIVE_META_GRANT
    return None


@register_rule("PASSIVE隐式出场条件", 2)  # P53-FIX-2
def _rule_passive_implicit(rule, text, card):
    """「这个方法特殊召唤的这张卡的ATK·DEF变成10000」→PASSIVE"""
    if re.search(r'这个方法特殊召唤的这张卡的(?:攻击力|守备力|攻击力·守备力)变[成位]\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    # P??-FIX: 「特殊召唤的这张卡的等级变成N星/原本攻击力变成N」→PASSIVE
    # 如帝王海蛇③：特殊召唤的这张卡的等级变成4星，原本攻击力变成0
    if re.search(r'特殊召唤的这张卡的(?:等级|攻击力|守备力|攻击力·守备力|原本攻击力|原本守备力)[^，。\n]{0,20}变[成位]\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE贯通伤害", 2)  # 总线独角仙等
def _rule_passive_piercing(rule, text, card):
    """「这张卡向守备表示怪兽攻击的场合，给与...战斗伤害」→PASSIVE（贯通）"""
    # 匹配「向守备表示怪兽攻击(的场合|时)…给与…战斗伤害」——贯通伤害
    # 卡例：「自己场上存在的爬虫类族怪兽向守备表示怪兽攻击时，若攻击力超过那个守备力，给与对方基本分那个数值的战斗伤害」（狮头短吻鳄 4611269）
    # P??-FIX: 支持「攻击时」变体，并允许「若攻击力超过那个守备力」等中间文本
    # P??-FIX: 支持「攻击守备表示怪兽时」等直接动宾结构（如「幻兽 野角驼鹿」7576264）
    # 「攻击守备表示怪兽时」vs「向守备表示怪兽攻击时」两种日语语序
    if re.search(r'(?:攻击守备表示怪兽|向守备表示怪兽攻击)(?:的场合|时)[^。]{0,50}?(?:给与|给予)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE直接破坏(守备攻击)", 2)
def _rule_passive_destroy_on_attack(rule, text, card):
    """「这张卡攻击表侧守备表示的怪兽的场合，不进入伤害计算，那只怪兽直接破坏」→PASSIVE（直接破坏）
    P??-FIX: 扩展支持「向...怪兽攻击的场合，不进行伤害计算」模式（如"独家新闻摄影师"5244497）
    """
    # Pattern 1: 攻击表侧守备表示的怪兽的场合，不进入伤害计算
    if re.search(r'攻击(?:表侧)?守备表示[的]?怪兽的场合[,，]不(?:进入|进行)(?:伤害计算|战斗计算)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    # Pattern 2: 向...怪兽攻击的场合，不进行伤害计算（把那只怪兽破坏/除外等）
    # 如「独家新闻摄影师」：向持有比这张卡的攻击力高的守备力的场上表侧表示存在的怪兽攻击的场合，不进行伤害计算把那只怪兽破坏。
    if re.search(r'向[^，。\n]{0,80}怪兽攻击的场合[,，]不(?:进入|进行)(?:伤害计算|战斗计算)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    # Pattern 3: 对...守备表示怪兽进行攻击时/的场合，不经过/不进行/不进入损伤/伤害/战斗计算
    # 如「圆盘斗士」19612721：这张卡对守备力2000以上的守备表示怪兽进行攻击时，不经过损伤计算而直接将其破坏。
    if re.search(r'对[^，。\n]{0,80}守备表示怪兽进行攻击(?:时|的场合)[，]?\s*(?:不经过|不进入|不进行)(?:损伤计算|伤害计算|战斗计算)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    return None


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
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个)[^，。\n]{0,15}?(?:攻击力|守备力|攻击力·守备力)[^，。\n]{0,20}?(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # Computed value: 这张卡的攻击力上升...数量×1000 (may have intervening condition)
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个)[^，。\n]{0,15}?(?:攻击力|守备力|攻击力·守备力)[^，。\n]{0,20}?(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:发动|才能|(?:\d|每)回合)', text):
            return TC.PASSIVE
    # Reference value: based on original ATK/DEF of linked/referenced monster
    # e.g., "①：这张卡的攻击力上升这张卡所连接区的「幻变骚灵」怪兽的原本攻击力数值。"
    # (may have intervening condition)
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:这张卡(?:的)?|这个)[^，。\n]{0,15}?(?:攻击力|守备力|攻击力·守备力)[^，。\n]{0,20}?(?:上升|下降|变成|为).*(?:(?:原本)?(?:攻击力|守备力)(?:数值)?)', text):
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
    # 场上全体怪兽的ATK/DEF永续数值变化（如"①：场上的地属性怪兽的攻击力·守备力上升500"）
    # P??-FIX: 支持条件从句前缀——如「当自己场上的「电池人-单二型」全部攻击表示的场合：每有1只「电池人-单二型」，自己场上的全部机械族怪兽攻击力上升500」
    # 使用.*?允许条件从句（当...的场合等）在 stat 提升描述之前出现
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:场上|自己场上)的[^，。\n]{0,30}(?:怪兽)?的?(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 场上/自己场上怪兽的ATK/DEF永续数值变化——计算值变体（如"自己场上的怪兽的攻击力上升并让对方场上的怪兽的攻击力下降这张卡的超量素材数量×100"）
    # 使用.*?允许前缀与被修饰词之间存在间隔成分（如"②：让自己场上的..."中的"让"）
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*).*?(?:场上|自己场上)的[^，。\n]{0,30}(?:怪兽)?的?(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # 装备怪兽的ATK/DEF永续数值变化（如"②：有这张卡装备的怪兽的攻击力·守备力上升...×400"）
    # 冰水艇 霓石海神盔虾等：装备卡状态下的永续攻守加成
    # P??-FIX: 扩展支持「把」前缀变体（如「章鲛」的「把这张卡装备的怪兽攻击力变成0」）和省略「的」的情况
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*)(?:(?:用这个效果)?(?:(?:把|有)))?这张卡装备的怪兽(?:的)?[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    if re.search(r'(?:^|[\u2460-\u2473][：:]\s*)(?:(?:用这个效果)?(?:(?:把|有)))?这张卡装备的怪兽(?:的)?[^，。\n]{0,40}?(?:攻击力|守备力|攻击力·守备力)(?:上升|下降|变成|为).+[×x]\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    # PASSIVE: 条件节+隐含主语攻击力/守备力数值变化
    # 如卡7019529'空中的昆虫兵':'攻击风属性的怪兽时，伤害阶段时攻击力上升1000'
    # 条件句(攻击/战斗...时/场合)后紧跟攻击力/守备力上升/下降→隐含'这张卡'主语
    # 注意：第二段[^。\n]允许逗号分隔条件从句和效果内容
    if re.search(r'(?:攻击|战斗)[^。\n]{0,40}(?:时|的场合)[^。\n]{0,60}(?:攻击力|守备力|攻击力·守备力)[^。\n]{0,20}(?:上升|下降|变成|为)\d+', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE_CONDITIONAL_SELF_RESTRICTION", 2)  # P51-ARCH-2
def _rule_passive_restrict(rule, text, card):
    """「自己场上没有其他的XX卡存在的场合，这张卡不能攻击」"""
    if re.search(r'(?:自己|己方)场上没有其他的?.{0,10}存在的场合[,，]这张卡不能(?:攻击|发动|作为)', text):
        return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式2: 条件性特殊召唤限制——"自己不能把...特殊召唤"（无"才能发动"的被动自肃）
    # 例："这张卡的效果发动的回合，自己不能把光属性以外的怪兽特殊召唤"
    if re.search(r'(?:自己|己方)不能[把将][^，。\n]{0,40}(?:特殊召唤|召唤)', text):
        if not re.search(r'(?:才能发动|可以发动)', text) and '发动。' not in text:
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式3: "自己不是「XX」怪兽不能特殊召唤"（无"才能发动"的被动自肃）
    # 例："这张卡的效果发动的回合，自己不是「急袭猛禽」怪兽不能特殊召唤"
    # P??-FIX: 允许"不能"和"特殊召唤"之间有中间文本（如"不能从额外卡组特殊召唤"）
    if re.search(r'自己不是「[^」]+」怪兽不能[^。，\n]{0,50}?(?:特殊召唤|召唤)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式4: "这张卡在召唤·反转召唤·特殊召唤的回合不能攻击"
    # 如卡通怪兽的召唤回合攻击限制（卡7171149「卡通古代的机械巨人」等）
    if re.search(r'(?:这张卡|此卡)在(?:召唤·反转召唤·特殊召唤|召唤·特殊召唤|召唤|反转召唤)的回合不能(?:攻击|发动|作为素材)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    return None


@register_rule("CONDITIONAL_NORMAL_SUMMON_MODIFICATION", 2)  # P51-ARCH-1
def _rule_conditional_ns_mod(rule, text, card):
    """「自己场上有XX卡N张以上存在的场合，可以不用解放作召唤」"""
    if re.search(r'(?:存在的场合|时)[,，]这张卡可以不用解放作召唤', text):
        return TC.CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    return None


@register_rule("PASSIVE条件自毁", 2)  # P50-ARCH-1
def _rule_conditional_self_destroy(rule, text, card):
    """「没有场地魔法存在的场合这张卡破坏」或「有XX存在的场合这张卡破坏」"""
    if re.search(r'(?:没有|不存在).{0,20}(?:场合|时).{0,5}这张卡破坏', text):
        if not re.search(r'才能发动|的场合才能', text):
            return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    # 正向条件：有XX存在的场合这张卡破坏（彼岸的恶鬼 鲁比坎泰等）
    if re.search(r'有.{0,30}存在的(?:场合|时).{0,5}这张卡破坏', text):
        if not re.search(r'才能发动|的场合才能', text):
            return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    return None


@register_rule("PASSIVE直接攻击", 2)  # 电气长颈鹿等
def _rule_passive_direct_attack(rule, text, card):
    """「这张卡可以直接攻击」→PASSIVE（永续效果）
        「这张卡不能直接攻击」→PASSIVE（永续效果·自肃）
        P??-FIX: 「在同1次的战斗阶段中可以作2次攻击」→PASSIVE（永续效果·多段攻击）"""
    if re.search(r'(?:可以|不能)直接攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            # P??-FIX: 「场合」是直接攻击的发动条件（如「的场合，这张卡可以直接攻击」）而非主动触发标记
            # 移除「场合」排除——场合可能是条件状语（直接攻击前出现）而非触发关键词
            # P??-FIX: 「这个回合」语境下直接攻击是回合限制效果描述，而非永续PASSIVE
            # 例：「羽翼散射」的「不能直接攻击对方玩家」是发动后的回合限制
            if re.search(r'这个回合', text):
                return None
            return TC.PASSIVE
    # P??-FIX: 多段攻击——「这张卡可以作N次攻击」「这张卡可以进行N次攻击」
    if re.search(r'(?:可以|进行|能).{0,50}(?:[2-9]|两|多|二|三|四|五|六|七|八|九)+(?:次|回).{0,10}攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 多段攻击——数量词前置模式「最多N次可以向怪兽攻击」
    if re.search(r'(?:[2-9]|两|多|二|三|四|五|六|七|八|九)+(?:次|回).{0,50}(?:可以|进行|能).{0,20}攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE战斗伤害免除", 2)  # 武僧战士等
def _rule_passive_battle_damage_immunity(rule, text, card):
    """「这张卡进行战斗使控制者受到的战斗伤害为0」→PASSIVE（永续战斗伤害变更）"""
    if re.search(r'进行战斗.{0,40}(?:战斗伤害|伤害)(?:变成|[为是])0', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    # P??-FIX: 泛用伤害归零被动效果——不限于战斗伤害
    # 如「混沌No.6 先史遗产 混沌大西洲巨人」①：这张卡的效果发动过的回合，对方受到的全部伤害变成0。
    # 排除条件用「才能发动/可以发动」而非「发动」，因为「发动过的回合」中的「发动」是条件描述词而非激活标记。
    if re.search(r'(?:受到.{0,40})?(?:战斗|效果)?伤害(?:变成|[为是])0', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 伤害反射/共有——「对自己的战斗伤害让对方也承受」等被动伤害转移效果
    # 如「抒情歌鸲-吟诵椋鸟」③：超量召唤的这张卡的战斗发生的对自己的战斗伤害让对方也承受。
    if re.search(r'(?:自己受到的?|对自己的)[^，。\n]{0,40}伤害[让使][^，。\n]{0,15}也(?:承受|受到)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    return None


@register_rule("仪式召唤条件", 0)
def _rule_ritual(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'\u300c[^\u300d]+\u300d\u964d\u4e34', text):
        return TC.RITUAL_CONDITION
    return None


@register_rule("召唤规则", 1)
def _rule_summon_rule(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'(?:才能从额外卡组特殊召唤|不能通常召唤.{0,20}必须用)', text):
        return TC.SUMMON_RULE
    if re.search(r'不用.{0,10}(?:召唤|特殊召唤).{0,5}不能(?:特殊召唤|召唤)', text):
        return TC.SUMMON_RULE
    # P??-FIX: 允许中间文本（如"不能从卡组特殊召唤"）——卡6616912 时械神 加百利恩
    if re.search(r'(?:这张卡|此卡)不能[^，。\n]{0,30}(?:特殊召唤|被特殊召唤|召唤·特殊召唤)', text):
        return TC.SUMMON_RULE
    # "不是从XX不能特殊召唤"（如"这张卡不是从墓地中不能特殊召唤"=cannot be Special Summoned except from GY）
    if re.search(r'(?:这张卡|此卡)不是从[^，。\n]{0,20}不能(?:特殊召唤|召唤)', text):
        return TC.SUMMON_RULE
    if re.search(r'只能通过.{0,20}(?:来召唤|才能特殊召唤|来特殊召唤)', text):
        return TC.SUMMON_RULE
    # PXX-FIX: 扩展到40字符以覆盖"用以上记的卡为融合素材的融合召唤才能特殊召唤"等长条件
    if re.search(r'这张卡用.{0,40}才能(?:从.{0,40})?特殊召唤', text):
        return TC.SUMMON_RULE
    if re.search(r'(?:解放|除外|送去墓地).{0,20}的场合才能(?:特殊召唤|通常召唤|召唤)', text):
        return TC.SUMMON_RULE
    # P53-FIX-1: "把.{0,50}」的场合才能特殊召唤"——万物创世龙变体
    # "场合"不代表触发式效果，整句语义是"只有通过解放满足条件才能特殊召唤"
    if re.search(r'把.{0,50}」的场合才能特殊召唤', text):
        # 确保前面无"发动"关键词
        prefix = text[:text.find('的场合才能特殊召唤')] if '的场合才能特殊召唤' in text else ''
        if '发动' not in prefix:
            return TC.SUMMON_RULE
    if re.search(r'把自己场上.*?解放.{0,20}才能(?:特殊召唤|通常召唤)', text):
        return TC.SUMMON_RULE
    # 素材行残余，按召唤规则处理
    if re.match(r'^[\u300c\+×x\d\s怪兽只族属性]+$', text):
        return TC.SUMMON_RULE
    # XYZ叠放召唤变体：「这张卡也能从自己场上的...超量怪兽...重叠来超量召唤」
    # PXX-FIX: 支持「在自己场上」变体（如「银河眼光波刃龙」使用「在」而非「从」）
    if re.search(r'也能[^。]*?自己场上.{0,30}(?:超量|XYZ|エクシーズ).{0,20}重叠来超量召唤', text):
        return TC.SUMMON_RULE
    # P??-FIX: 通过解放作通常召唤变体——「这张卡也能把N只怪兽解放作召唤」
    # 如「守护神 艾克佐迪亚」①效果：这张卡也能把5只怪兽解放作召唤。
    if re.search(r'也能把[^，。\n]*解放[^，。\n]*作召唤', text):
        return TC.SUMMON_RULE
    # 召唤时机限制：「这张卡的连接召唤不在主要阶段2不能进行」
    if re.search(r'召唤不在.{0,40}不能进行', text):
        return TC.SUMMON_RULE
    return None


@register_rule("使用限制", 2)
def _rule_use_restriction(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'(?:不能作为|不能当作).{0,10}(?:素材|召唤)', text):
        return TC.USE_RESTRICTION
    # §2.4.1.5: 把这张卡作为[同调/融合/链接/超量]素材的场合...不能使用
    if re.search(r'作为.{0,15}(?:同调|融合|超量|链接|连接|XYZ)素材.{0,30}不能使用', text):
        return TC.USE_RESTRICTION
    # 变体: 作为超量素材...不是[XX]不能使用 / 不是[XX]怪兽的[XX]召唤不能使用
    if re.search(r'(?:作为.{0,20}素材|不能作为.{0,20}素材).{0,30}不是.{0,20}(?:不能使用|不能.{0,10}召唤)', text):
        return TC.USE_RESTRICTION
    if re.search(r'不是.{0,20}(?:昆虫族|龙族|魔法师族|战士族|机械族|不死族|水族|炎族|岩石族|鸟兽族|植物族|雷族|兽族|兽战士族|恐龙族|鱼族|海龙族|爬虫类族|念动力族|幻神兽族|创造神族|幻龙族|电子界族|幻想魔族).{0,10}(?:超量|同调|融合|链接|连接|XYZ).{0,10}不能使用', text):
        return TC.USE_RESTRICTION
    if re.search(r'(?:可以作为|可以当作)\d+只(?:的)?(?:数量解放|解放|祭品)', text):
        # 当文本含"才能发动"时，该模式若出现在"才能发动"之后则属于效果动作描述，
        # 而非规则声明（如"始源的帝王"②效果）。仅当匹配在"才能发动"之前或文本无"才能发动"时
        # 才视为USE_FACILITATION。
        if '才能发动' not in text:
            return TC.USE_FACILITATION
        m = re.search(r'(?:可以作为|可以当作)\d+只(?:的)?(?:数量解放|解放|祭品)', text)
        if m and m.end() <= text.find('才能发动'):
            return TC.USE_FACILITATION
    # P27新增·GAP-2 MATERIAL_ROLE_FLEX: 素材角色翻转——当作调整以外的怪兽使用
    # §2.4.1.5b: 正则覆盖「把这张卡当作调整以外的怪兽使用」「可以当作调整怪兽使用/作为素材」
    m = re.search(r'(?:可以)?(?:把这张卡)?当作调整(?:以外)?的怪兽使用', text)
    if not m:
        m = re.search(r'(?:可以)?当作(?:调整|非调整)怪兽(?:使用|作为素材)', text)
    if m:
        preceding = text[:m.start()]
        if '不能' not in preceding:
            return TC.USE_FACILITATION
    # PXX-FIX: 素材等级替代效果——"把这张卡在...使用的场合，可以把这张卡的等级当作N星使用"
    # 如「切割鲨」(7150545) ②
    if re.search(r'把这张卡在[^。]*使用的场合[，]?\s*可以把这张卡[^。]*当作\d+星', text):
        return TC.USE_FACILITATION
    return None


@register_rule("PASSIVE / 代破", 3)
def _rule_passive(rule, text, card):
    # P??-FIX: 扩展匹配「可以作为...的代替」句式（如"寄生融合虫"6205579的①效果）
    # 原匹配仅检查连续"作为代替"或"可以作为代替"，但部分卡片使用
    # 「可以作为<对象>的代替」句式（"作为"和"代替"之间插入了替代对象）。
    # 用正则统一匹配两种模式。
    if ('作为代替' in text or '可以作为代替' in text or re.search(r'可以作为[^。，\n]*?的代替', text)) and '才能发动' not in text:
        return TC.PASSIVE_SUBSTITUTE
    # 标准PASSIVE
    if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and '才能发动' not in text:
        # P??-FIX: 文本含主动发动描述（"可以...发动"等）→ 非PASSIVE
        # 如"自己·对方回合自己可以把「魔弹」魔法·陷阱卡从手卡发动"
        # 这类文本应交由IGNITION/Quick Effect规则处理
        if re.search(r'可以.{0,80}发动', text):
            pass
        else:
            return TC.PASSIVE
    # PASSIVE_CONDITIONAL_SELF_DESTROY: "没有XX的场合这张卡破坏"
    if re.search(r'没有.{0,30}(?:的场合|时).{0,5}这张卡破坏', text) and '才能发动' not in text:
        return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    # AUTO_APPLY stat: "用原本攻击力上升" / "用原本攻击力和原本守备力上升"
    if re.search(r'用原本(?:攻击力|守备力|攻击力和原本守备力)(?:上升|变成)', text) and '才能发动' not in text:
        return TC.PASSIVE
    # 条件性自肃: "没有...的场合，这张卡不能攻击"
    if re.search(r'没有.{0,20}(?:的场合|时).{0,5}这张卡不能', text) and '才能发动' not in text:
        return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # PASSIVE immunity: "不受XX影响"/"不会成为XX对象"/"不会被XX破坏"/"以...为对象的XX无效"
    if (re.search(r'(?:不受|不会成为|不会被|以[^。，\n]{0,40}为对象[^。，\n]{0,40}(?:效果)?无效[化]?)', text)
        and '才能发动' not in text
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE attack restriction: "对方不能选择...作为攻击对象"（被动攻击限制）
    # 卡例：协议守卫者 5329790 ①“对方不能选择这张卡所连接区的怪兽作为攻击对象”
    if (re.search(r'不能选择.{0,80}作为攻击对象', text)
        and '才能发动' not in text
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE effect target immunity: "不能把...作为效果的对象"（被动效果对象免疫）
    # 卡例：码丽丝<兵卒>三月兔 20938824 ②“对方不能把有这张卡位于所连接区的「码丽丝」连接怪兽作为效果的对象。”
    if (re.search(r'不能把[^。，\n]{0,80}作为效果的对象', text)
        and '才能发动' not in text
        and '可以发动' not in text):
        return TC.PASSIVE
    # PENDULUM_SCALE_PASSIVE: 灵摆区持续自肃效果（无"发动"关键词、无触发条件）
    # 如"自己不是X属性怪兽不能灵摆召唤"、"自己不是X属性不能灵摆召唤"
    if (card.pendulum_scale is not None
        and '发动' not in text
        and re.search(r'(?:不是|没有).{0,20}(?:不能灵摆召唤|不能特殊召唤|不能召唤)', text)):
        return TC.PENDULUM_SCALE_PASSIVE
    # PASSIVE: 永续置换效果——"不去[位置]而[动作]"（如"战斗破坏的怪兽不去墓地而除外"）
    # 匹配「不去墓地而除外」「不去墓地回到卡组」「不去墓地从游戏中除外」等无发动关键词的永续置换效果
    if re.search(r'不去[^。，\n]{0,15}(?:墓地|手卡|卡组|场上)(?:而|回到|返回|从[^。，\n]{0,15}除外)', text):
        if '才能发动' not in text and '可以发动' not in text:
            return TC.PASSIVE
    # PXX-FIX: 「当作魔法卡使用」——怪兽作为魔法卡在魔法与陷阱区域盖放的永续效果
    # 如「古遗物-死镰」(20292186) ① / 「古遗物-环刃」(8873112) ①
    if re.search(r'当作魔法卡使用', text) and '才能发动' not in text:
        return TC.PASSIVE
    return None


@register_rule("反转", 4)
def _rule_flip(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.match(r'^反转[：∶:]', text):
        return TC.ON_FLIP
    # 新卡格式：这张卡反转的场合发动 / 此卡反转的场合发动
    if re.search(r'(?:这张卡|此卡)反转的(?:场合|时)(?:，|,)?\s*发动', text):
        return TC.ON_FLIP
    return None


@register_rule("复合触发(阶段)", 5)
def _rule_compound_phase(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    # §2.4.1: 被动事件→阶段复合触发（"被送去墓地的回合的结束阶段才能发动"）
    # 匹配所有4个阶段：结束阶段、准备阶段、战斗阶段、主要阶段
    if re.search(r'(?:被[^的]+)的回合的(?:结束阶段|准备阶段|战斗阶段|主要阶段)才能发动', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    # P17修复: 非被动召唤事件→阶段复合触发
    # 如"同调召唤的回合的结束阶段才能发动"、"特殊召唤的回合的结束阶段才能发动"
    if re.search(r'(?:同调召唤|融合召唤|超量召唤|链接召唤|连接召唤|仪式召唤|特殊召唤)的回合的(?:结束阶段|准备阶段|战斗阶段|主要阶段)才能发动', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    # P42-1: 自身事件→阶段复合触发（Spirit回手等，可能无"才能发动"但含"发动"）
    if re.search(r'(?:这张卡|此卡)(?:召唤·反转|召唤·特殊召唤|召唤·反转召唤·特殊召唤|召唤)的回合的(?:结束阶段|准备阶段|战斗阶段|主要阶段)', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    # 下个准备阶段/结束阶段/战斗阶段/主要阶段模式
    if re.search(r'(?:被[^的]+)的下(?:个|一)(?:准备阶段|结束阶段|战斗阶段|主要阶段)才能发动', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    return None


@register_rule("手坑/从手卡发动", 6)
def _rule_handtrap(rule, text, card):
    if re.search(r'(?:从手卡|把这张卡从手卡).{0,10}(?:丢弃|送去墓地).{0,20}才能发动', text):
        if re.search(r'(?:怪兽效果|魔法|陷阱).{0,5}发动', text) and '之际' in text:
            return TC.ON_ANY
        if '之际' in text and '特殊召唤' in text:
            return TC.ON_SPECIAL_SUMMON_ATTEMPT
        if re.search(r'(?:怪兽效果|魔法|陷阱).{0,5}发动', text):
            return TC.ON_OTHER_CARD_ACTIVATE
        # 灰流丽/屋敷童型: "包含...效果的...发动时"
        if re.search(r'包含.{0,30}效果.{0,10}发动', text):
            return TC.ON_OTHER_CARD_ACTIVATE
        return TC.ON_ANY
    return None


@register_rule("ON_OTHER_CARD_ACTIVATE子类型", 7)
def _rule_opponent_activate_subtype(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'对方.{0,15}(?:怪兽的效果|怪兽效果|魔法卡|陷阱卡).{0,5}发动', text):
        return TC.ON_OTHER_CARD_ACTIVATE
    return None


@register_rule("SELF_SPECIAL_SUMMONS_EXACT_NAME", 7)  # P23: 必须在召唤事件(8)之前匹配
def _rule_self_ss_exact_name(rule, text, card):
    """自己把「XX」特殊召唤的场合"""
    if re.search(r'自己把「([^」]+)」特殊召唤的场合', text):
        return TC.SELF_SPECIAL_SUMMONS_EXACT_NAME
    if re.search(r'自己对「([^」]+)」的特殊召唤成功时', text):
        return TC.SELF_SPECIAL_SUMMONS_EXACT_NAME
    return None


@register_rule("Quick Effect双方回合", 9)  # P56-ARCH-2
def _rule_quick_both_turns(rule, text, card):
    """自己·对方的回合也能发动——Quick Effect标识"""
    if re.search(r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动', text):
        return TC.ON_OTHER_CARD_ACTIVATE  # Quick Effect，非具体触发条件
    return None


@register_rule("FIELD_ARCHETYPE_LIMIT", 2)  # P50-ARCH-1
def _rule_field_archetype_limit(rule, text, card):
    """「XX」怪兽在场上只能有N只表侧表示存在"""
    if re.search(r'「([^」]+)」怪兽在场上只能有(\d+)只表侧表示存在', text):
        return TC.FIELD_ARCHETYPE_LIMIT  # P50新增·字段级场上数量锁
    return None


@register_rule("NAME_ON_FIELD_LIMIT", 2)  # P50-ARCH-1
def _rule_name_on_field_limit(rule, text, card):
    """「XX」在自己场上只能有N张/只表侧表示存在（自名在场限制）"""
    if re.search(r'「([^」]+)」在(?:自己)?场上只能有(\d+)[张只]表侧表示存在', text):
        return TC.NAME_ON_FIELD_LIMIT  # P50新增·同名在场限制
    return None


@register_rule("召唤事件", 8)
def _rule_summon_events(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    summon = [
        (r'通常召唤成功', TC.ON_NORMAL_SUMMON), (r'反转召唤成功', TC.ON_FLIP_SUMMON),
        (r'仪式召唤成功', TC.ON_RITUAL_SUMMON), (r'融合召唤成功', TC.ON_FUSION_SUMMON),
        (r'同调召唤成功', TC.ON_SYNCHRO_SUMMON), (r'超量召唤成功', TC.ON_XYZ_SUMMON),
        (r'链接召唤成功|连接召唤成功', TC.ON_LINK_SUMMON), (r'灵摆召唤成功', TC.ON_PENDULUM_SUMMON),
        (r'特殊召唤成功', TC.ON_SPECIAL_SUMMON), (r'召唤成功', TC.ON_SUMMON),
        (r'特殊召唤的场合', TC.ON_SPECIAL_SUMMON), (r'召唤的场合', TC.ON_SUMMON),
    ]
    for pat, tc in summon:
        if re.search(pat, text):
            return tc
    return None


@register_rule("特殊召唤之际(非手坑)", 9)
def _rule_ss_attempt(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if '之际' in text and '才能发动' not in text and '特殊召唤之际' in text:
        return TC.ON_SPECIAL_SUMMON_ATTEMPT
    return None


@register_rule("AUTO_APPLY_ON_SUMMON", 10)
def _rule_auto_apply(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'(?:召唤|特殊召唤)(?:时|的回合)适用', text):
        return TC.AUTO_APPLY_ON_SUMMON
    return None


@register_rule("离场/战斗/交互事件", 11)
def _rule_leave_field_events(rule, text, card):
    # ===== 事件型触发条件（即使含"才能发动"也是触发，非cost） =====
    # 阶段触发："战斗阶段开始时才能发动"等
    # P??-FIX: 排除“直到…结束阶段时”等持续时间描述——此时“结束阶段时”是
    # 效果持续时长的限定语（如“直到这个回合的结束阶段时”），并非触发时机。
    # 若“结束阶段/准备阶段/战斗阶段/主要阶段”前有“直到/直至/为止”等
    # 持续时间关键词，则该阶段词不是触发时机，跳过匹配。
    _duration_prefixes = ['直到', '直至', '为止']
    def _is_duration_phrase(text, phase_word, match_start):
        """检查phase_word是否被持续时间前缀修饰"""
        # 检查phase_word前40个字符内是否有持续时间前缀
        prefix_region = text[max(0, match_start - 40):match_start]
        for dp in _duration_prefixes:
            if dp in prefix_region:
                return True
        return False
    # 若文本含"才能发动"，阶段描述是发动条件而非被动触发时机
    # 例："自己的主要阶段时...才能发动" → IGNITION（由优先级12的规则处理）
    if '才能发动' not in text:
        phase_events = [
            (r'结束阶段(?:时|的场合|开始|以)', TC.ON_END_PHASE),
            # P??-FIX: "自己结束阶段发动" / "结束阶段发动" → ON_END_PHASE（卡6285791 邪恶蠕虫兽）
            (r'结束阶段发动', TC.ON_END_PHASE),
            (r'每次(?:自己的?|对方的?)?结束阶段', TC.ON_END_PHASE),
            # P??-FIX: "准备阶段发动"（卡6616912 时械神 加百利恩）
            (r'准备阶段发动', TC.ON_STANDBY_PHASE),
            (r'准备阶段(?:时|的场合|开始|以)', TC.ON_STANDBY_PHASE),
            (r'每次(?:自己的?|对方的?)?准备阶段', TC.ON_STANDBY_PHASE),
            # P??-FIX: "战斗阶段结束时"（卡6616912 时械神 加百利恩）
            (r'战斗阶段(?:结束)?(?:时|的场合|开始|以)', TC.ON_BATTLE_PHASE),
            (r'主要阶段(?:时|的场合|开始|以)', TC.ON_MAIN_PHASE),
        ]
        for pat, tc in phase_events:
            m = re.search(pat, text)
            if m:
                # 检查匹配到的阶段词是否被"直到/直至/为止"等修饰（持续时间描述）
                # 若是，则跳过匹配——这是效果持续时长限定，不是触发时机
                if _is_duration_phrase(text, m.group(), m.start()):
                    continue
                return tc
    
    # 战破/伤害步骤触发——含"时/场合"触发关键词且后接cost"才能发动"
    # 如"这张卡的攻击破坏对方怪兽时，把这张卡1个超量素材取除才能发动"
    event_trigger_events = [
        (r'这张卡[的]?(?:战斗|攻击)破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
        (r'(?:自己的)?怪兽战斗破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
        (r'被(?:战斗[·.]?效果|战斗|效果)破坏的场合', TC.ON_DESTROYED),
        (r'被对方破坏(?:的场合|时)', TC.ON_DESTROYED_BY_OPPONENT),
        (r'伤害计算时', TC.ON_DAMAGE_STEP_CALC),
        (r'伤害步骤开始时', TC.ON_DAMAGE_STEP_START),
        (r'伤害步骤结束时', TC.ON_DAMAGE_STEP_END),
        (r'伤害计算后', TC.ON_DAMAGE_STEP_AFTER),
        (r'攻击宣言', TC.ON_ATTACK_DECLARED),
        # 受到攻击触发——"受到...攻击的场合"（如幻影妖精8687195）
        (r'受到[^。，\n]{0,40}攻击的场合', TC.ON_ATTACK_DECLARED),
        # 送墓触发——从手卡以外/场上/卡组送去墓地的场合
        (r'送去墓地的场合', TC.ON_SENT_TO_GY),
        # 战斗伤害触发——"给与对方战斗伤害时才能发动"等事件型触发
        (r'(?:给予|给与).{0,8}战斗伤害', TC.ON_BATTLE_DAMAGE),
        # 卡片发动触发——"怪兽的效果·魔法·陷阱卡发动时"等（对方/自己/任意方动作触发）
        (r'(?:怪兽(?:的)?效果[·・]魔法[·・]陷阱卡|魔法[·・]陷阱卡)发动(?:时|的场合)', TC.ON_OTHER_CARD_ACTIVATE),
    ]
    for pat, tc in event_trigger_events:
        if re.search(pat, text):
            return tc
    
    # 若文本含"才能发动"，这是主动效果(IGNITION类)，不是被动触发
    # 事件词(除外/破坏/回到手卡等)即使出现在"才能发动"之前也是cost/条件，不是触发
    # 交给CONDITIONAL_IGNITION规则处理
    if '才能发动' in text:
        return None
    
    # Spell/Trap卡不能作为融合/同调/超量/链接素材——跳过ON_USED_AS_MATERIAL模式
    # 由CONDITIONAL_IGNITION（优先级12）或魔法·陷阱卡默认触发（优先级14）处理
    if card.card_type in (CardType.SPELL, CardType.TRAP) and re.search(r'作为(?:同调|融合|链接|连接|超量)素材', text):
        return None
    
    events = [
        # Owner细分
        (r'被对方的效果破坏', TC.ON_DESTROYED_BY_OPPONENT_EFFECT),
        (r'被对方战斗破坏', TC.ON_DESTROYED_BY_OPPONENT_BATTLE),
        # P??-FIX: 被[中间文本]对方[中间文本]战斗破坏——如「被和对方怪兽的战斗破坏」（§章鲛#2584136）
        (r'被[^。，\n]{0,15}对方[^。，\n]{0,15}战斗破坏', TC.ON_DESTROYED_BY_OPPONENT_BATTLE),
        (r'被自己的效果破坏|被己方的效果破坏', TC.ON_DESTROYED_BY_OWN),
        (r'因对方.{0,10}送去墓地|被对方.{0,10}送去墓地', TC.ON_SENT_TO_GY_BY_OPPONENT),
        (r'因自己.{0,10}送去墓地|被自己.{0,10}送去墓地', TC.ON_SENT_TO_GY_BY_OWN),
        (r'被对方除外', TC.ON_BANISHED_BY_OPPONENT),
        (r'因对方从场上离开', TC.ON_LEFT_FIELD_BY_OPPONENT),
        (r'因对方.{0,5}送去墓地', TC.ON_SENT_TO_GY),
        (r'被对方除外', TC.ON_BANISHED),
        # 来源细分——P25修复·精确子类型匹配
        (r'从手卡被除外|从手卡除外的场合|从手卡除外的', TC.ON_BANISHED_FROM_HAND),
        (r'从手卡·墓地除外的场合|从手卡·墓地(?:被)?除外的', TC.ON_BANISHED_FROM_HAND_GY),
        (r'从墓地除外的场合|从墓地除外的', TC.ON_BANISHED_FROM_GY),
        (r'从场上除外的场合|从场上除外的|从自己场上除外的', TC.ON_BANISHED_FROM_FIELD),
        (r'从卡组除外的场合|从卡组(?:被)?里侧除外的|从卡组除外的', TC.ON_BANISHED_FROM_DECK),
        # 通用
        # P??-FIX: 被[中间文本]战斗破坏——如「被和对方怪兽的战斗破坏」中先被上方对手模式捕获，
        # 但仍有纯「被...战斗破坏」无「对方」词的兜底
        (r'被战斗破坏', TC.ON_BATTLE_DESTROYED),
        (r'被[^。，\n]{0,20}战斗破坏', TC.ON_BATTLE_DESTROYED),
        (r'被.{0,8}的?效果破坏', TC.ON_EFFECT_DESTROYED),
        (r'被破坏', TC.ON_DESTROYED),
        (r'被[^。，\n]{0,20}送去墓地', TC.ON_SENT_TO_GY),
        (r'从场上离开', TC.ON_LEAVE_FIELD),
        (r'被除外', TC.ON_BANISHED),
        (r'被解放', TC.ON_TRIBUTED),
        (r'回到手卡', TC.ON_RETURNED_TO_HAND),
        (r'回到卡组|返回卡组', TC.ON_RETURNED_TO_DECK),
        (r'作为(?:同调|融合|链接|连接|超量)素材', TC.ON_USED_AS_MATERIAL),
        # 战斗
        (r'攻击宣言', TC.ON_ATTACK_DECLARED),
        # Note: ON_BATTLE_DAMAGE moved to event_trigger_events list above to allow
        # matching even when text contains "才能发动" (e.g. card 7102732 effect ③)
        # (r'(?:给予|给与).{0,8}战斗伤害', TC.ON_BATTLE_DAMAGE),
        # P49-FIX-2: 非自身主语战斗破坏——3种精确句式
        (r'自己的「([^」]+)」怪兽的战斗让怪兽被破坏(?:的)?时/?(?:场合)', TC.ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER),
        (r'自己的「([^」]+)」怪兽战斗破坏(?:对方)?怪兽时/场合', TC.ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER),
        # P49-FIX-2: 泛用非自身主语战破（第12期使役式+直陈式）
        (r'(?:怪兽|\S+)的战斗让怪兽被破坏(?:送去墓地)?的?时/?(?:场合)', TC.ON_BATTLE_DESTROYED_MONSTER_ALL),
        (r'(?:怪兽|\S+)怪兽的战斗让(?:对方)?怪兽被破坏(?:的)?场合', TC.ON_BATTLE_DESTROYED_MONSTER_ALL),
        (r'(?:怪兽|\S+)怪兽战斗破坏(?:对方)?怪兽时/场合', TC.ON_BATTLE_DESTROYED_MONSTER_ALL),
        # P18修复: 自身约束战破（"这张卡战斗破坏..."）
        (r'这张卡[的]?(?:战斗|攻击)破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
        (r'(?:自己的)?怪兽战斗破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
        (r'伤害计算时', TC.ON_DAMAGE_STEP_CALC),
        (r'伤害步骤开始时', TC.ON_DAMAGE_STEP_START),
        (r'伤害步骤结束时', TC.ON_DAMAGE_STEP_END),
        (r'伤害计算后', TC.ON_DAMAGE_STEP_AFTER),
        (r'伤害步骤', TC.ON_DAMAGE_STEP),
        # 交互
        (r'成为.{1,60}对象', TC.ON_TARGETED),
        # P57-ARCH-2: 观察者型触发条件——以字段卡为对象的效果发动时
        (r'以这张卡以外的自己场上.{0,15}为对象.{0,15}发动', TC.ON_EFFECT_TARGETING_ARCHETYPE),
        (r'以.{0,20}为对象.{0,10}(?:发动的效果|魔法.{0,3}陷阱卡.{0,3}发动|怪兽效果)', TC.ON_ANY_EFFECT_TARGETING),
        # P57-ARCH-2: ON_EFFECT_TARGETING_EXACT_NAME——以指定卡名为对象的效果发动
        (r'以「([^」]+)」为对象.{0,10}发动', TC.ON_EFFECT_TARGETING_EXACT_NAME),
        (r'以这张卡以外的.{0,30}为对象的效果.{0,10}发动', TC.ON_EFFECT_TARGETING_CARD_TYPE),
        (r'连锁\d+以上', TC.ON_CHAIN),
        (r'受到.{0,5}效果伤害', TC.ON_EFFECT_DAMAGE),
        (r'被装备卡装备|卡被装备', TC.ON_EQUIPPED),
        # 阶段
        (r'结束阶段(?:时|的场合)', TC.ON_END_PHASE),
        (r'每次(?:自己的?|对方的?)?结束阶段', TC.ON_END_PHASE),
        (r'准备阶段(?:时|的场合|开始)', TC.ON_STANDBY_PHASE),
        (r'每次(?:自己的?|对方的?)?准备阶段', TC.ON_STANDBY_PHASE),
        # P??-FIX: "战斗阶段结束时"（卡6616912 时械神 加百利恩）
        (r'战斗阶段(?:结束)?(?:时|的场合|开始)', TC.ON_BATTLE_PHASE),
        (r'主要阶段(?:时|的场合|开始)', TC.ON_MAIN_PHASE),
        (r'(?:基本分|LP)(?:变化|回复|支付)', TC.ON_LP_CHANGE),
        # 其他
        (r'抽卡(?:时|的场合|阶段)', TC.ON_DRAW),
        (r'被丢弃(?:时|的场合)', TC.ON_DISCARD),
        (r'对方(?:把|怪兽|魔法|陷阱|从|在|卡组|场上|墓地|的效果|手卡).{0,30}(?:发动|召唤|特殊召唤)', TC.ON_OTHER_CARD_ACTIVATE),
        # P??-FIX: 自身/对方回合有其他卡发动触发——"自己回合有场地魔法卡发动的场合"等
        (r'(?:自己|对方)回合有[^，。\n]{0,30}发动的场合', TC.ON_OTHER_CARD_ACTIVATE),
        (r'超量素材被取除', TC.ON_DETACHED_AS_XYZ_MATERIAL),
        (r'成为超量素材', TC.ON_ATTACHED_AS_XYZ_MATERIAL),
        # 自身特召触发
        (r'自己把.{0,10}特殊召唤的场合', TC.SELF_SPECIAL_SUMMONS_EXACT_NAME),
    ]
    for pat, tc in events:
        m = re.search(pat, text)
        if m:
            # 同样检查阶段类匹配是否被“直到/直至/为止”修饰（持续时间描述）
            if tc in (TC.ON_END_PHASE, TC.ON_STANDBY_PHASE, TC.ON_BATTLE_PHASE, TC.ON_MAIN_PHASE):
                if _is_duration_phrase(text, m.group(), m.start()):
                    continue
            return tc
    return None


@register_rule("CONDITIONAL_IGNITION / IGNITION", 12)
def _rule_conditional_ignition(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    has_activation = (
        '才能发动' in text or
        '可以发动' in text or
        bool(re.search(r'可以.{0,40}(?:特殊召唤|加入手卡|破坏|除外|送去墓地|回到)', text)) or
        '1回合1次' in text or
        '自己的主要阶段' in text or
        bool(re.search(r'发动[。]', text))
    )
    if has_activation:
        if re.search(r'(?:这张卡|此卡)在手卡.{0,10}墓地', text):
            return TC.CONDITIONAL_IGNITION_FROM_HAND_GY
        if re.search(r'(?:这张卡|此卡)在手卡', text):
            return TC.CONDITIONAL_IGNITION_FROM_HAND
        if re.search(r'(?:这张卡|此卡)在墓地', text):
            return TC.CONDITIONAL_IGNITION_FROM_GY
        if re.search(r'(?:这张卡|此卡)在除外', text):
            return TC.CONDITIONAL_IGNITION_FROM_BANISH
        if re.search(r'这张卡在灵摆区域存在', text):
            return TC.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE
        # IGNITION_FROM_PENDULUM_ZONE: 灵摆区无条件起动效果（自身从灵摆区特召）
        # 灵摆效果文本含"这张卡特殊召唤"，无"时/场合"触发词和场上条件
        if (re.search(r'(?:这张卡|此卡).{0,10}(?:特殊召唤|从灵摆区)', text)
            and not re.search(r'(?:场合|时)', text)
            and card.pendulum_scale is not None):
            return TC.IGNITION_FROM_PENDULUM_ZONE
        if re.search(r'(?:自己|对方)场上.{0,15}的场合才能发动', text):
            return TC.ON_ACTIVATION_CONDITIONAL
        # §2.4.1.7: IGNITION_FROM_HAND 优先于 IGNITION——「从手卡特殊召唤」无触发词
        if re.search(r'(?:这张卡|此卡).{0,10}从手卡特殊召唤', text) and not re.search(r'(?:场合|时|召唤成功)', text):
            return TC.IGNITION_FROM_HAND
        return TC.IGNITION
    return None


@register_rule("IGNITION_FALLBACK (旧卡无关键词起动效果)", 12.5)
def _rule_ignition_fallback(rule, text, card):
    """旧卡无关键词起动效果——文本无「时/场合/回合/阶段/才能发动/可以发动」但有动作动词
    适用于旧卡用陈述句表述起动效果的模式
    例：「树叶妖精」(6979239)——装备在这张卡上的1张装备卡送去墓地。对方玩家受到500分的伤害。
    """
    if '才能发动' in text or '可以发动' in text:
        return None
    if re.search(r'(?:时|的场合|回合|阶段|攻击宣言|伤害计算)', text):
        return None
    if re.search(r'(?:只要|若|不受|不会成为|不能被|不能作为|代替|视为)', text):
        return None
    if re.search(r'(?:送去墓地|丢弃去墓地|给与[^。，\n]{0,30}伤害|受到[^。，\n]{0,30}伤害)', text):
        return TC.IGNITION
    return None


@register_rule("IGNITION_FROM_HAND (自身特召)", 13)
def _rule_ignition_from_hand(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'(?:这张卡|此卡).{0,10}从手卡特殊召唤', text) and not re.search(r'(?:场合|时|召唤成功)', text):
        return TC.IGNITION_FROM_HAND
    return None


@register_rule("ON_ADDED_TO_HAND (检索/加入手卡触发)", 9.5)
def _rule_added_to_hand(rule, text, card):
    """检测检索/加入手卡触发条件
    匹配模式："这张卡加入手卡的场合"、"卡加入手卡时"等被动触发句式。
    排除：主动"从XX加入手卡"（那是CAST效果本身，不是触发条件）。
    """
    # 被动触发：被加入手卡时/的场合
    if re.search(r'(?:被)?加入手卡(?:时|的场合)', text):
        return TC.ON_ADDED_TO_HAND
    # 友方效果使卡加入手卡后触发
    if re.search(r'卡加入手卡(?:时|的场合)', text) and '才能发动' not in text:
        return TC.ON_ADDED_TO_HAND
    # 检索句式："从卡组把...加入手卡"是主动效果描述（检索行为本身不是触发条件），
    # 但"从卡组被加入手卡时"是触发条件。
    if re.search(r'从(?:卡组|墓地|除外).{0,20}被?加入手卡(?:时|的场合)', text):
        return TC.ON_ADDED_TO_HAND
    return None


@register_rule("魔法·陷阱卡默认触发", 14)
def _rule_spell_trap_default(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if card.card_type in (CardType.SPELL, CardType.TRAP):
        if re.search(r'(?:场上|自己|对方).{0,15}(?:存在|的场合|时).{0,10}才能发动', text):
            return TC.ON_ACTIVATION_CONDITIONAL
        if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and '才能发动' not in text and '可以发动' not in text:
            return TC.PASSIVE
        return TC.IGNITION
    return None


def detect_trigger(text: str, card: Card) -> TC:
    """使用规则注册表检测触发条件"""
    for rule in _sorted_rules():
        result = rule.match(rule, text, card)
        if result is not None:
            return result
    return TC.UNKNOWN


# ===== 规则声明检测（独立于规则表） =====

def detect_rule_declaration(text: str, card: Card) -> Optional[Effect]:
    """检测卡片级的规则声明（卡名替代等）
    §2.4.1.9: NAME_TREATED_AS_ARCHETYPE → 追加到 Card.archetypes 标注来源 RULE_OVERRIDE
    NAME_TREATED_AS_SPECIFIC_CARD → 不生成 Effect 对象（非效果，信息已通过 Card.treated_as_name 在数据库层捕获）
    """
    if re.search(r'(?:这张卡的卡名(?:只要在[^存]*存在)?|卡名只要在[^存]*存在)当作\u300c([^\u300d]+)\u300d使用', text):
        # §2.4.1.9: 不生成 Effect 对象（非效果，不属于效果文本分段）
        # 卡名变更信息已在 Card.treated_as_name 字段中捕获，无需创建 Effect 占位
        return None
    m = re.search(r'(?:在)?规则上也当作\u300c([^\u300d]+)\u300d(?:卡)?使用', text)
    if m:
        archetype_name = m.group(1)
        if archetype_name not in card.archetypes:
            card.archetypes.add(archetype_name)
        # §2.4.1.9: 不生成 Effect 对象（非效果，不属于效果文本分段）
        return None
    return None


# ===== 效果属性判定 =====

def spell_speed(eff: Effect, card: Card, text: str) -> int:
    """判定效果的法术速度
    P56-ARCH-2: TriggerSubjectClassifier——"其他卡"主语→SS2
    P57-FIX-1: 灵摆效果spell_speed规则（魔法卡规则→SS2/SS1/SS0）
    P30-GAP-2: ON_DAMAGE_STEP及其子类型(CALC/START/AFTER/END)继承统一spell_speed逻辑
    伤害步骤内可发动的效果受游戏规则限制（仅反击陷阱SS3、ATK/DEF变更即时效果SS2、
    必发诱发效果SS1可发动），但不影响spell_speed的判定——spell_speed由效果本身的
    卡牌类型和文本特征决定，damage_step阶段的额外限制由TIMING_WINDOW表中的
    低窗口值（0.10~0.30）统一体现。
    """
    tc = eff.trigger_condition
    # P30-GAP-2: ON_DAMAGE_STEP子类型从底层触发条件逻辑继承，spell_speed判定路径与普通触发一致
    if tc in (TC.PASSIVE, TC.PASSIVE_SUBSTITUTE, TC.RITUAL_CONDITION, TC.SUMMON_RULE,
              TC.AUTO_APPLY_ON_SUMMON, TC.USE_RESTRICTION, TC.USE_FACILITATION,
              TC.PASSIVE_META_GRANT, TC.NAME_TREATED_AS_ARCHETYPE,
              TC.NAME_TREATED_AS_SPECIFIC_CARD, TC.PENDULUM_SCALE_PASSIVE,
              TC.PASSIVE_CONDITIONAL_SELF_DESTROY,
              TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION):
        return 0
    # P57-FIX-1: 灵摆效果spell_speed推演
    is_pendulum_zone = (hasattr(eff.activation_source, 'name') and eff.activation_source.name == "PENDULUM_ZONE")
    if is_pendulum_zone:
        if tc in (TC.ON_EFFECT_TARGETING_ARCHETYPE, TC.ON_EFFECT_TARGETING_EXACT_NAME,
                  TC.ON_EFFECT_TARGETING_CARD_TYPE, TC.ON_ANY_EFFECT_TARGETING,
                  TC.ON_OTHER_CARD_ACTIVATE):
            return 2  # 响应型灵摆效果=魔法卡效果→SS2
        if tc in (TC.IGNITION, TC.IGNITION_FROM_PENDULUM_ZONE):
            return 1  # 灵摆区起动效果→效仿通常魔法
        if tc in (TC.PASSIVE, TC.PASSIVE_META_GRANT, TC.PASSIVE_CONDITIONAL_SELF_DESTROY):
            return 0
    if card.card_type == CardType.TRAP and card.trap_type and card.trap_type.name == "COUNTER":
        return 3
    if card.card_type == CardType.SPELL and card.spell_type and card.spell_type.name == "QUICKPLAY":
        return 2
    if card.card_type == CardType.TRAP:
        return 2
    # P57-ARCH-2: ON_EFFECT_TARGETING族→自动SS2
    if tc in (TC.ON_EFFECT_TARGETING_ARCHETYPE, TC.ON_EFFECT_TARGETING_EXACT_NAME,
              TC.ON_EFFECT_TARGETING_CARD_TYPE, TC.ON_ANY_EFFECT_TARGETING):
        return 2
    if card.card_type == CardType.MONSTER:
        # P32-G1/P1: 回合/阶段/步骤通配扩展：覆盖伤害步骤/结束阶段/准备阶段/抽卡阶段
        for p in QUICK_EFFECT_PATTERNS:
            if re.search(p, text):
                return 2
    if tc == TC.ON_SPECIAL_SUMMON_ATTEMPT:
        return 2
    # P56-ARCH-2: "其他卡"主语→SS2
    if card.card_type == CardType.MONSTER and re.search(r'(?:其他卡|另外的)', text):
        if re.search(r'(?:其他卡|另外的).{0,15}(?:效果|发动)', text):
            return 2
    if card.card_type == CardType.MONSTER and '对方' in text:
        # P48-EMP-3: 放宽为30字符以覆盖长状语
        # PXX-SYNC: 扩展动作动词集以覆盖除外/破坏/送去墓地/回到等触发事件（§2.3.1 banished triggers）
        if re.search(r'对方.{0,30}(?:特殊召唤|召唤|把怪兽|把卡|发动|进行|除外|破坏|送去墓地|回到|返回)', text):
            return 2
    # ON_OTHER_CARD_ACTIVATE + 手卡发动 = 天然SS2（灰流丽/屋敷童型）
    if tc == TC.ON_OTHER_CARD_ACTIVATE and re.search(r'(?:从手卡|把这张卡从手卡).{0,10}(?:丢弃|送去墓地)', text):
        return 2
    return 1


def timing_word(text: str) -> TimingWord:
    """判定时机用语"""
    if '之际' in text:
        return TimingWord.AT_THE_MOMENT_OF
    if '场合' in text:
        return TimingWord.IF
    if '时' in text:
        return TimingWord.WHEN
    return TimingWord.IF


def is_mandatory(text: str, trigger_condition=None) -> bool:
    """判定是否强制效果
    P52-FIX-9: 旧卡IGNITION效果default is_mandatory=False
    仅当触发条件为ON_*（被动触发）且无"可以"时默认is_mandatory=True。
    IGNITION（主动发动）效果本质上是玩家选择是否发动的，旧卡文本使用陈述句是措辞惯例而非必发约束。
    """
    has_optional = '可以' in text.split('。')[0]
    if has_optional:
        return False
    # P52-FIX-9: IGNITION/主动发动效果默认可选（非强制）
    if trigger_condition is not None:
        tc_name = trigger_condition.name if hasattr(trigger_condition, 'name') else str(trigger_condition)
        ignition_types = {
            'IGNITION', 'IGNITION_FROM_HAND', 'IGNITION_FROM_PENDULUM_ZONE',
            'CONDITIONAL_IGNITION_FROM_HAND', 'CONDITIONAL_IGNITION_FROM_GY',
            'CONDITIONAL_IGNITION_FROM_HAND_GY', 'CONDITIONAL_IGNITION_FROM_BANISH',
            'CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE',
        }
        if tc_name in ignition_types:
            return False
    return True


def is_quick_effect(text: str) -> bool:
    """判定是否Quick Effect"""
    return any(re.search(p, text) for p in
               [r'对方回合也能发动', r'自己·对方', r'双方回合', r'任一方的回合',
                r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动'])


def frequency(text: str, card: Card) -> FrequencyRestriction:
    """判定频率限制
    P57-FIX-6: PER_ZONE_ENTRY_ONE_TIME_USE——"只在灵摆区域存在才有1次"
    """
    # P57-FIX-6: PER_ZONE_ENTRY_ONE_TIME_USE
    if re.search(r'只在?这张卡在(?:灵摆|魔法与陷阱)区域存在才有\d次', text):
        return FrequencyRestriction.PER_ZONE_ENTRY_ONE_TIME_USE
    if '这个卡名的效果1回合只能使用1次' in text:
        return FrequencyRestriction.HARD_OPT_CARDNAME
    # HARD_OPT_CARDNAME_VARIANT2——全卡选发HARD OPT（"这个卡名的效果1回合只能有1次使用其中任意1个"）
    if re.search(r'这个卡名的效果1回合只能有1次使用其中任意1个', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME
    # P27: HARD_OPT_PER_EFFECT_SELECTIVE——单个编号单向频率限制
    if re.search(r'这个卡名的[\u2460-\u2473]的效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    # P??-FIX: 「卡名」的①的效果1回合只能使用1次（「卡名」前缀变体）
    if re.search(r'「[^」]+」的[\u2460-\u2473]的效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    # P54-FIX-5: 共享OPT——"这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    if re.search(r'这个卡名的[\u2460-\u2473]+的效果1回合只能有1次使用其中任意1个', text):
        return FrequencyRestriction.SHARED_OPT
    # HARD_OPT_CARDNAME_VARIANT——"这个卡名的效果在决斗中只能使用1次"（卡名级决斗限制）
    if re.search(r'这个卡名的效果在决斗中只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_DUEL
    # HARD_OPT_DUEL——"决斗中只能使用1次"（一场决斗一次）
    if re.search(r'(?:决斗中|在决斗中)只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_DUEL
    if '这个卡名的卡在1回合只能发动1张' in text:
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF
    # HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF_V2——"这张卡名的卡1回合只能发动1张"（旧式翻译变体）
    if re.search(r'这张卡名的卡1回合只能发动1张', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF
    if re.search(r'\u300c[^\u300d]+\u300d在1回合只能发动1张', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH
    if re.search(r'这个卡名的[\u2460-\u2473]+的?效果1回合各能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    # P??-FIX: 「卡名」的①②...的效果1回合各能使用1次（「卡名」前缀变体）
    if re.search(r'「[^」]+」的[\u2460-\u2473]+的?效果1回合各能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    # HARD_OPT_PER_EFFECT_VARIANT——"可以各使用1次"措辞变体（交换"各"位置）
    if re.search(r'这个卡名的[\u2460-\u2473]+的?效果1回合可以各使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    # P52-FIX-8: TWICE_PER_TURN——"1回合最多2次"
    if re.search(r'1回合(?:最多|可以)2次', text):
        return FrequencyRestriction.TWICE_PER_TURN
    # OPT_OPPONENT_TURN——"对方回合1次"（仅在对方回合可用1次）
    if re.search(r'对方回合1次', text):
        return FrequencyRestriction.OPT_OPPONENT_TURN
    # SOFT_OPT_PER_EFFECT——"这个效果1回合只能使用1次"(单个效果软限制)
    if re.search(r'这个效果1回合只能使用(\d+)次', text):
        return FrequencyRestriction.SOFT_OPT_PER_EFFECT
    # OR_OUTPUT_ONE_PER_TURN——产出侧二选一（"加入手卡或特殊召唤"等，非"从以下效果选择"格式）
    # §2.5: 匹配A或B模式（A=动作/产出, B=动作/产出），排除scopes的"从A或B"来源选择
    # 需二次确认——要求"或"前后均为动作词（特殊召唤/加入手卡/送去墓地/除外/回到/破坏等），
    # 而非位置词（手卡/墓地/卡组/场上等），以区分"从手卡或墓地"这类来源选择
    if re.search(r'(加入手卡或特殊召唤|(?:特殊召唤|加入手卡|送去墓地|除外|回到|破坏|解放|丢弃|抽卡).*?或.*?(?:特殊召唤|加入手卡|送去墓地|除外|回到|破坏|解放|丢弃|抽卡))', text):
        return FrequencyRestriction.OR_OUTPUT_ONE_PER_TURN
    # P49-FIX-5: HARD_OPT_PER_EFFECT_SINGLE——"那个效果1回合只能使用1次"
    if re.search(r'那个效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SINGLE
    # P49-FIX-5 变体："那个效果1回合只能有1次使用"（措辞变体）
    if re.search(r'那个效果1回合只能有1次使用', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SINGLE
    # P49-FIX-4: SUMMON_FREQ——召唤频率限制由Card.summon_frequency_restriction管理
    # （在card_db.py的Card加载阶段提取，非效果层面）
    # CHOOSE_ONE_PER_TURN——"1回合1次，从以下效果选择1个发动/适用"
    if re.search(r'1回合1次.*从以下效果中?(?:选择|选)\d个(?:发动|适用)', text):
        return FrequencyRestriction.CHOOSE_ONE_PER_TURN
    # SOFT_OPT_VARIANT——"1回合只能使用1次"（不含其他前缀的通用软限制）
    if re.search(r'1回合只能使用1次', text):
        return FrequencyRestriction.SOFT_OPT
    if '1回合1次' in text:
        return FrequencyRestriction.SOFT_OPT

    # P30-GAP-6: RESOURCE_BOUNDED自检——素材/指示物消耗效果
    # 消耗有限共享资源（超量素材/指示物/祭品等）的效果，频率由资源可用性自然限制
    if re.search(r'取除.{0,10}(?:超量素材|超量|素材|指示物)', text):
        return FrequencyRestriction.RESOURCE_BOUNDED
    if re.search(r'把.{0,10}(?:作为祭品|解放)', text):
        return FrequencyRestriction.RESOURCE_BOUNDED
    if re.search(r'丢弃.{0,10}(?:作为|才能)', text):
        return FrequencyRestriction.RESOURCE_BOUNDED

    # ONE_TIME_USE 自动判定规则（§2.5）：仅对NORMAL/QUICKPLAY/RITUAL魔法和NORMAL陷阱自动标记
    # 永续魔法·场地魔法·装备魔法·永续陷阱·反击陷阱发动后留在场上→不在此列
    if card.card_type == CardType.SPELL:
        if card.spell_type in (SpellType.NORMAL, SpellType.QUICKPLAY, SpellType.RITUAL):
            return FrequencyRestriction.ONE_TIME_USE
    elif card.card_type == CardType.TRAP:
        if card.trap_type == TrapType.NORMAL:
            return FrequencyRestriction.ONE_TIME_USE
    return FrequencyRestriction.NO_RESTRICTION


def targeting(text: str) -> TargetType:
    """判定取对象类型
    
    P41-3: "选...回到手卡/回到卡组" → 不取对象（选在效果处理时而非发动前）
    P45: "才能发动。选..." → 不取对象（"选"是效果处理中的选择）
    "以...为对象"优先 → 始终为取对象
    """
    if '选择' in text or '选' in text:
        # "以...为对象"始终取对象（优先级最高）
        if re.search(r'以.{0,15}为对象', text):
            return TargetType.OBJECT
        # P41-3: "选...回到手卡/回到卡组" 在OCG裁定中通常不取对象
        if re.search(r'选.{0,20}(?:回到手卡|回到卡组|回到持有者手卡|回到持有者卡组)', text):
            return TargetType.NON_OBJECT
        # P45: "才能发动。选..." → 效果处理中的选择，不取对象
        if re.search(r'才能发动[。．.]选', text):
            return TargetType.NON_OBJECT
        if '选' in text and '发动' in text:
            return TargetType.OBJECT
    return TargetType.NOT_APPLICABLE


# ===== 触发约束规则注册表 =====

@dataclass
class ConstraintRule:
    """触发约束检测规则"""
    name: str
    priority: int
    constraint_type: str
    match: Callable[['ConstraintRule', str], Optional[TriggerConstraint]]


_CONSTRAINT_RULES: list[ConstraintRule] = []


def register_constraint(name: str, priority: int) -> Callable:
    """装饰器：注册触发约束检测规则"""
    def decorator(fn):
        _CONSTRAINT_RULES.append(ConstraintRule(name=name, priority=priority, constraint_type="", match=fn))
        return fn
    return decorator


@register_constraint("对方魔法发动限定", 1)
def _crule_spell(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方把魔法卡发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_SPELL_ACTIVATION")
    return None

@register_constraint("对方陷阱发动限定", 2)
def _crule_trap(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方(?:的|把)陷阱卡发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_TRAP_ACTIVATION")
    return None

@register_constraint("对方怪兽效果限定", 3)
def _crule_monster_eff(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方把怪兽效果发动|对方怪兽的效果发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_MONSTER_EFFECT_ACTIVATION")
    return None

@register_constraint("对方恰好特召1只", 4)
def _crule_ss_exact_one(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方只把怪兽1只|只把怪兽1只特殊召唤', text):
        return TriggerConstraint(constraint_type="OPPONENT_SS_EXACTLY_ONE")
    return None

@register_constraint("对方怪兽是特殊召唤的", 4.5)
def _crule_opponent_monster_ss(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'和特殊召唤的怪兽进行战斗', text):
        return TriggerConstraint(constraint_type="OPPONENT_MONSTER_IS_SPECIAL_SUMMONED")
    return None

@register_constraint("召唤方式过滤", 5)
def _crule_summon_type(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'(?:同调召唤成功|融合召唤成功|超量召唤成功|链接召唤成功|仪式召唤成功)', text):
        return TriggerConstraint(constraint_type="SUMMON_TYPE_FILTER")
    return None

@register_constraint("LP条件", 6)
def _crule_lp(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'自己基本分比对方(?:少|多)', text):
        return TriggerConstraint(constraint_type="SELF_LP_LOWER")
    return None

@register_constraint("场上存在特定卡名", 7)
def _crule_specific_card(rule, text):
    """框架指定: 场上有表侧表示的「XX」存在的场合——提取精确卡名到scope"""
    m = re.search(r'场上.{0,5}有表侧表示的「([^」]+)」存在的场合', text)
    if m:
        return TriggerConstraint(constraint_type="FIELD_HAS_SPECIFIC_CARD",
            scope=ScopeCondition(scope_type="EXACT_NAME", value=m.group(1)))
    m = re.search(r'(?:自己|对方)场上有「([^」]+)」存在的场合', text)
    if m:
        return TriggerConstraint(constraint_type="FIELD_HAS_SPECIFIC_CARD",
            scope=ScopeCondition(scope_type="EXACT_NAME", value=m.group(1)))
    return None

@register_constraint("墓地字段+卡片类型", 8)
def _crule_gy_arch(rule, text):
    """框架指定: 自己墓地有「XX」仪式魔法卡存在的场合
    提取字段名+卡片类型到scope"""
    m = re.search(r'自己墓地有「([^」]+)」(.{0,20})存在的场合', text)
    if m:
        field_name = m.group(1)
        card_desc = m.group(2).strip()
        scope = ScopeCondition(scope_type="ARCHETYPE", value=field_name)
        return TriggerConstraint(constraint_type="GY_HAS_ARCHETYPE_CARDTYPE", scope=scope)
    return None

@register_constraint("被本家效果破坏", 9)
def _crule_arch_destroy(rule, text):
    """框架指定: 被名字带有「XX」的卡的效果破坏——提取字段名"""
    m = re.search(r'被名字带有「([^」]+)」的卡的效果破坏', text)
    if m:
        return TriggerConstraint(constraint_type="DESTROYED_BY_ARCHETYPE_EFFECT",
            scope=ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))
    m = re.search(r'被「([^」]+)」卡的效果破坏', text)
    if m:
        return TriggerConstraint(constraint_type="DESTROYED_BY_ARCHETYPE_EFFECT",
            scope=ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))
    return None

@register_constraint("触发源scope过滤", 10)
def _crule_source_scope(rule, text):
    """框架指定: TRIGGER_SOURCE_SCOPE——提取触发源怪兽的能力/种族/属性到scope"""
    # ABILITY类型
    ability_map = {'灵魂': 'SPIRIT', '调整': 'TUNER', '二重': 'GEMINI', '反转': 'FLIP', '卡通': 'TOON', '同盟': 'UNION'}
    for kw, ab in ability_map.items():
        if re.search(rf'{kw}怪兽.{{0,10}}(?:召唤|特殊召唤|被破坏|被送去墓地|被除外|战斗破坏)', text):
            return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
                scope=ScopeCondition(scope_type="ABILITY", value=ab))
    # RACE类型
    race_match = re.search(r'([一-鿿]+族)怪兽.{0,10}(?:召唤|特殊召唤|被破坏|被送去墓地)', text)
    if race_match:
        return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
            scope=ScopeCondition(scope_type="RACE", value=race_match.group(1)))
    # ATTRIBUTE类型
    attr_match = re.search(r'([光暗地水炎风神])属性怪兽.{0,10}(?:召唤|特殊召唤|被破坏|被送去墓地)', text)
    if attr_match:
        return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
            scope=ScopeCondition(scope_type="ATTRIBUTE", value=attr_match.group(1)))
    # ARCHETYPE类型
    arch_match = re.search(r'「([^」]+)」怪兽.{0,10}(?:召唤|特殊召唤|被破坏|被送去墓地)', text)
    if arch_match:
        return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
            scope=ScopeCondition(scope_type="ARCHETYPE", value=arch_match.group(1)))
    return None

@register_constraint("非自身效果特殊召唤", 10.5)
def _crule_not_self_activated(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'自己不是因自身效果特殊召唤的场合', text):
        return TriggerConstraint(constraint_type="NOT_SELF_ACTIVATED")
    return None

@register_constraint("回合限定", 11)
def _crule_turn(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    # 优先匹配前缀模式：^对方回合的 / ^自己回合的（剥离后继续匹配）
    if re.match(r'^对方回合的', text):
        return TriggerConstraint(constraint_type="OPPONENT_TURN")
    if re.match(r'^自己回合的', text):
        return TriggerConstraint(constraint_type="OWN_TURN")
    # 非剥离模式：^对方回合 / ^自己主要阶段(?!才能发动)
    if re.search(r'^对方回合', text):
        return TriggerConstraint(constraint_type="OPPONENT_TURN")
    if re.search(r'^自己主要阶段(?!才能发动)', text):
        return TriggerConstraint(constraint_type="OWN_TURN")
    return None

@register_constraint("连锁位置限定", 11.5)
def _crule_chain_link(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    """AFTER_CHAIN_LINK——需要指定连锁位置"""
    m = re.search(r'连锁(\d+)以上', text)
    if m:
        return TriggerConstraint(constraint_type="AFTER_CHAIN_LINK", min_value=int(m.group(1)))
    return None

@register_constraint("自身位置约束", 12)
def _crule_self_pos(rule, text):
    if re.search(r'这张卡在墓地存在的', text):
        return TriggerConstraint(constraint_type="SELF_IN_GY")
    if re.search(r'这张卡在除外(?:状态|中)', text):
        return TriggerConstraint(constraint_type="SELF_IN_BANISH")
    if re.search(r'(?:这张卡|此卡)在怪兽区域存在', text):
        return TriggerConstraint(constraint_type="SELF_IN_MONSTER_ZONE")
    # P57-FIX-1: 灵摆区位置约束
    if re.search(r'在灵摆(?:卡)?区域存在', text):
        return TriggerConstraint(constraint_type="SELF_IN_PENDULUM_ZONE")
    return None

@register_constraint("战斗相关", 13)
def _crule_battle(rule, text):
    """框架指定: BATTLE_OPPONENT_ATK_RANGE——提取min_atk/max_atk; SELF_MONSTER_IN_BATTLE; EXCLUDES_SELF"""
    # §2.4.2 提取规则8 + §4.3 双惩罚说明: 提取min_atk(攻击力X以上)和max_atk(攻击力X以下)
    # 主模式: "攻击力X以上Y以下" (双端) 或 "攻击力X以上" (仅下限)
    m = re.search(r'攻击力(\d+)以上(?:(\d+)以下)?.{0,10}(?:怪兽|进行战斗)', text)
    if m:
        min_val = int(m.group(1))
        max_val = int(m.group(2)) if m.group(2) else None
        return TriggerConstraint(constraint_type="BATTLE_OPPONENT_ATK_RANGE",
                                  min_value=min_val, max_value=max_val)
    # 单独的攻击力X以下模式（仅上限，无以上限定）
    m2 = re.search(r'攻击力(\d+)以下.{0,10}(?:怪兽|进行战斗)', text)
    if m2:
        return TriggerConstraint(constraint_type="BATTLE_OPPONENT_ATK_RANGE",
                                  min_value=0, max_value=int(m2.group(1)))
    # §2.4.2 提取规则10: "这张卡以外的自己怪兽进行战斗" → 复合约束
    if re.search(r'这张卡以外的自己怪兽进行战斗', text):
        return TriggerConstraint(constraint_type="SELF_MONSTER_AND_EXCLUDES_SELF")
    if re.search(r'自己怪兽进行战斗', text):
        return TriggerConstraint(constraint_type="SELF_MONSTER_IN_BATTLE")
    if re.search(r'这张卡以外的(?:自己)?怪兽', text):
        return TriggerConstraint(constraint_type="EXCLUDES_SELF_AS_PARTICIPANT")
    return None

@register_constraint("通用场上条件", 14)
def _crule_field_cond(rule, text):
    if re.search(r'(?:自己|对方)场上有.{0,20}(?:存在的场合|时|存在[，,。；;]|存在$)', text):
        constraint = TriggerConstraint(constraint_type="FIELD_CONDITION")
        type_count = re.search(r'(融合|同调|超量|链接|仪式)怪兽(\d+)只以上', text)
        if type_count:
            constraint.constraint_type = "FIELD_CONDITION_CARDTYPE_COUNT"
            constraint.min_value = int(type_count.group(2))
            type_map = {'融合': 'FUSION', '同调': 'SYNCHRO', '超量': 'XYZ', '链接': 'LINK', '仪式': 'RITUAL'}
            constraint.scope = ScopeCondition(scope_type="MONSTER_CARD_TYPE_SINGLE",
                                              value=type_map.get(type_count.group(1), ''))
        return constraint
    return None

@register_constraint("场上统计比较条件", 15)  # P57-ARCH-3
def _crule_field_stat_comp(rule, text):
    """检测场上跨卡比较型条件
    例: "场上的攻击力最高的怪兽在对方场上存在的场合"
    """
    from model.card import FieldStatComparison
    patterns = [
        (r'(?:场上|自己场上|对方场上).{0,10}(?:攻击力|ATK).{0,5}(?:最高|最低|最大|最小)', 'ATK'),
        (r'(?:场上|自己场上|对方场上).{0,10}(?:守备力|DEF).{0,5}(?:最高|最低|最大|最小)', 'DEF'),
        (r'(?:场上|自己场上|对方场上).{0,10}(?:等级|阶级).{0,5}(?:最高|最低|最大|最小)', 'LEVEL'),
    ]
    for pat, metric in patterns:
        m = re.search(pat, text)
        if m:
            mode = "HIGHEST" if re.search(r'最高|最大', m.group(0)) else "LOWEST"
            comp_scope = "ALL_MONSTERS"
            if '自己场上' in m.group(0):
                comp_scope = "SELF_MONSTERS"
            elif '对方场上' in m.group(0):
                comp_scope = "OPPONENT_MONSTERS"
            
            target = "ON_OPPONENT_FIELD"
            if '自己场上' in text[text.find(m.group(0)):]:
                target = "ON_SELF_FIELD"
            
            fsc = FieldStatComparison(
                comparison_metric=metric,
                comparison_mode=mode,
                comparison_scope=comp_scope,
                target_condition=target,
                P_condition_met=0.55,
            )
            return TriggerConstraint(
                constraint_type="FIELD_STAT_COMPARISON",
                field_stat_comparison=fsc,
            )
    return None

@register_constraint("手卡0张条件", 15.1)
def _crule_hand_empty(rule, text):
    """手卡条件: 自己手卡是0张的场合才能发动
    P58: (新增) HAND_EMPTY"""
    if re.search(r'自己手卡[是]?0张的场合才能发动', text):
        return TriggerConstraint(constraint_type="HAND_EMPTY")
    return None

@register_constraint("除外数量条件", 15.2)
def _crule_banish_count(rule, text):
    """除外条件: 自己的除外状态的卡有3张以上的场合才能发动
    P58: (新增) BANISH_COUNT"""
    m = re.search(r'自己的除外状态(?:的卡|的卡)?有(\d+)张(?:以上|以下)的场合才能发动', text)
    if m:
        return TriggerConstraint(constraint_type="BANISH_COUNT", min_value=int(m.group(1)))
    return None

@register_constraint("卡组数量条件", 15.3)
def _crule_deck_count(rule, text):
    """卡组条件: 自己卡组的卡在5张以下的场合才能发动
    P58: (新增) DECK_COUNT"""
    m = re.search(r'自己卡组的卡[在]?(\d+)张(?:以下|以上)的场合才能发动', text)
    if m:
        return TriggerConstraint(constraint_type="DECK_COUNT", min_value=int(m.group(1)))
    return None


def trigger_constraint(text: str) -> Optional[TriggerConstraint]:
    """提取触发约束 — 使用规则注册表"""
    _CONSTRAINT_RULES.sort(key=lambda r: r.priority)
    for rule in _CONSTRAINT_RULES:
        result = rule.match(rule, text)
        if result is not None:
            return result
    return None


# ===== P56-ARCH-2: TriggerSubjectClassifier =====

def classify_trigger_subject(text: str):
    """从触发条件文本中提取主语类型
    
    OPPONENT（"对方"）、SELF_OR_OPPONENT（"自己·对方"或"双方"）、
    OTHER（"其他卡"、"另外的"）、SELF_ONLY（"自己"或无标记者）
    """
    from model.card import TriggerSubject
    if re.search(r'(?:其他卡|另外的)', text):
        return TriggerSubject.OTHER
    if re.search(r'自己[··]对方|双方', text):
        return TriggerSubject.SELF_OR_OPPONENT
    if '对方' in text:
        return TriggerSubject.OPPONENT
    if '自己' in text:
        return TriggerSubject.SELF_ONLY
    return TriggerSubject.SELF_ONLY  # 默认自身


# ===== CompoundTrigger / AlternativeTrigger 构建 =====

# P28: USE_RESTRICTION 时效维度检测
_restriction_duration_patterns = [
    (r'只要这张卡在场上存在', 'WHILE_ON_FIELD'),
    (r'在(.+?)的回合', 'THIS_TURN'),
    (r'这个回合', 'THIS_TURN'),
]

def restriction_duration(text: str) -> str:
    """P28: 从 USE_RESTRICTION 文本提取时效维度"""
    # WHILE_ON_FIELD_THIS_TURN: 场上+当回合双重限制
    has_field = bool(re.search(r'只要这张卡在场上存在', text))
    has_turn = bool(re.search(r'(?:在.+?的回合|这个回合)', text))
    if has_field and has_turn:
        return 'WHILE_ON_FIELD_THIS_TURN'
    if has_field:
        return 'WHILE_ON_FIELD'
    if has_turn:
        return 'THIS_TURN'
    return 'PERMANENT'


def build_compound_trigger(text, eff):
    """构建 CompoundTrigger 结构
    P42-1: 新增4条自身事件→阶段复合触发
    §2.4.1: 扩展非被动召唤事件（同调召唤·融合召唤·超量召唤·链接召唤·特殊召唤）的回合复合触发（P17修复）
    以及「下个准备阶段」NEXT_TURN 时序模式
    """
    phase_map = {'结束阶段': 'ON_END_PHASE', '准备阶段': 'ON_STANDBY_PHASE',
                 '战斗阶段': 'ON_BATTLE_PHASE', '主要阶段': 'ON_MAIN_PHASE'}
    
    # 被动事件→阶段复合触发（如 "被送去墓地的回合的结束阶段"）
    m = re.search(r'(被[^的]+)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', text)
    if m:
        return CompoundTrigger(
            primary_trigger=m.group(1),
            secondary_constraint=phase_map.get(m.group(2), 'ON_END_PHASE'),
            temporal_relation="SAME_TURN"
        )
    
    # P17修复: 非被动召唤事件→阶段复合触发（如 "同调召唤的回合的结束阶段"）
    summon_event_patterns = [
        (r'(?:同调召唤|シンクロ召喚)的回合的', 'ON_SYNCHRO_SUMMON'),
        (r'(?:融合召唤|フュージョン召喚)的回合的', 'ON_FUSION_SUMMON'),
        (r'(?:超量召唤|エクシーズ召喚|XYZ召唤)的回合的', 'ON_XYZ_SUMMON'),
        (r'(?:链接召唤|リンク召喚|连接召唤)的回合的', 'ON_LINK_SUMMON'),
        (r'(?:仪式召唤|リチュー召喚)的回合的', 'ON_RITUAL_SUMMON'),
        (r'特殊召唤的回合的', 'ON_SPECIAL_SUMMON'),
    ]
    for pat, primary in summon_event_patterns:
        ms = re.search(pat + r'(结束阶段|准备阶段|战斗阶段|主要阶段)', text)
        if ms:
            return CompoundTrigger(
                primary_trigger=primary,
                secondary_constraint=phase_map.get(ms.group(1), 'ON_END_PHASE'),
                temporal_relation="SAME_TURN"
            )
    
    # 下个准备阶段/下个XXX阶段（NEXT_TURN 时序）
    m_next = re.search(r'(被[^的]+)的下(?:个|一)(准备阶段|结束阶段|战斗阶段|主要阶段)', text)
    if m_next:
        return CompoundTrigger(
            primary_trigger=m_next.group(1),
            secondary_constraint=phase_map.get(m_next.group(2), 'ON_STANDBY_PHASE'),
            temporal_relation="NEXT_TURN"
        )
    
    # P42-1: 自身事件→阶段复合触发（Spirit回手等）
    self_patterns = [
        (r'(?:这张卡|此卡)(?:召唤·反转)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED_OR_FLIPPED'),
        (r'(?:这张卡|此卡)(?:召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED_OR_SS'),
        (r'(?:这张卡|此卡)(?:召唤·反转召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS'),
        (r'(?:这张卡|此卡)(?:召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED'),
    ]
    for pat, primary in self_patterns:
        m2 = re.search(pat, text)
        if m2:
            return CompoundTrigger(
                primary_trigger=primary,
                secondary_constraint=phase_map.get(m2.group(1), 'ON_END_PHASE'),
                temporal_relation="SAME_TURN"
            )
    return None


def _resolve_alt_trigger_condition(sub_text: str, card: Optional[Card] = None) -> Optional[TC]:
    """对AlternativeTrigger的子段文本进行触发条件判定
    先尝试完整detect_trigger，若失败则回退到关键词推断。
    """
    if card is not None:
        tc = detect_trigger(sub_text, card)
        if tc is not None and tc != TC.UNKNOWN:
            return tc
    # 回退：基于关键词推断
    if '召唤' in sub_text:
        if '通常召唤' in sub_text:
            return TC.ON_NORMAL_SUMMON
        if '反转召唤' in sub_text or '反转' in sub_text:
            return TC.ON_FLIP_SUMMON
        if '灵摆召唤' in sub_text:
            return TC.ON_PENDULUM_SUMMON
        if '同调召唤' in sub_text:
            return TC.ON_SYNCHRO_SUMMON
        if '融合召唤' in sub_text:
            return TC.ON_FUSION_SUMMON
        if '超量召唤' in sub_text or 'XYZ召唤' in sub_text:
            return TC.ON_XYZ_SUMMON
        if '链接召唤' in sub_text or '连接召唤' in sub_text:
            return TC.ON_LINK_SUMMON
        if '仪式召唤' in sub_text:
            return TC.ON_RITUAL_SUMMON
        if '特殊召唤' in sub_text:
            return TC.ON_SPECIAL_SUMMON
        return TC.ON_SUMMON
    if '解放' in sub_text:
        return TC.ON_TRIBUTED
    if '破坏' in sub_text:
        return TC.ON_DESTROYED
    if '送去墓地' in sub_text or '送墓' in sub_text:
        return TC.ON_SENT_TO_GY
    if '除外' in sub_text:
        return TC.ON_BANISHED
    if '从场上离开' in sub_text or '离场' in sub_text:
        return TC.ON_LEAVE_FIELD
    if '反转' in sub_text:
        return TC.ON_FLIP
    if '伤害' in sub_text:
        return TC.ON_DAMAGE
    if '攻击' in sub_text or '战斗' in sub_text:
        return TC.ON_ATTACK_DECLARED
    return None


def build_alternative_trigger(text: str, card: Optional[Card] = None) -> Optional[AlternativeTrigger]:
    """构建 AlternativeTrigger 结构 (P47 §2.4.3)
    使用规范正则匹配「的场合/成功时/时...或者...的场合/成功时/时」双事件OR模式。
    处理步骤参见§2.4.3提取正则规范。
    """
    if '或者' not in text:
        return None

    # P47-FIX-7: Step 0 — 保护"召唤·特殊召唤"中的"·"不被误解为逻辑运算符
    # 在检测"或者"之前，先保存并恢复此模式
    protected_text = text
    protected_text = protected_text.replace('召唤·特殊召唤', '__SUMMON_OR_SS__')
    protected_text = protected_text.replace('召唤·反转', '__SUMMON_OR_FLIP__')
    protected_text = protected_text.replace('召唤·反转召唤·特殊召唤', '__SUMMON_OR_FLIPSUM_OR_SS__')

    # Step 1-2: 使用规范正则匹配
    alt_pattern = re.compile(
        r'(.+?)(的场合|成功时|时)(或者)(.+?)(的场合|成功时|时)'
    )
    m = alt_pattern.search(protected_text)
    if not m:
        return None

    option_a_raw = m.group(1).strip()
    option_b_raw = m.group(4).strip()
    # 恢复保护占位符
    option_a = option_a_raw.replace('__SUMMON_OR_SS__', '召唤·特殊召唤')
    option_b = option_b_raw.replace('__SUMMON_OR_SS__', '召唤·特殊召唤')
    option_a = option_a.replace('__SUMMON_OR_FLIP__', '召唤·反转')
    option_b = option_b.replace('__SUMMON_OR_FLIP__', '召唤·反转')
    option_a = option_a.replace('__SUMMON_OR_FLIPSUM_OR_SS__', '召唤·反转召唤·特殊召唤')
    option_b = option_b.replace('__SUMMON_OR_FLIPSUM_OR_SS__', '召唤·反转召唤·特殊召唤')

    # Step 3: 对每个子段分别调用trigger_condition判定
    tc_a = _resolve_alt_trigger_condition(option_a, card)
    tc_b = _resolve_alt_trigger_condition(option_b, card)

    # Step 6: 若两个子段匹配到同一枚举 → 不创建AlternativeTrigger，使用trigger_constraint
    if tc_a is not None and tc_b is not None and tc_a == tc_b:
        return None

    # Step 5: 若仅一个子段匹配 → 回退为传统单枚举，记录warning
    if tc_a is None or tc_b is None:
        import warnings
        warnings.warn(f'build_alternative_trigger: only one sub-condition matched for "{text}"')
        return None

    # Step 4: 两个子段均成功匹配到不同的trigger_condition → 创建AlternativeTrigger
    # 从概率表获取各子选项的timing_window
    from probability_tables import TIMING_WINDOW
    tc_a_str = tc_a.name if hasattr(tc_a, 'name') else str(tc_a)
    tc_b_str = tc_b.name if hasattr(tc_b, 'name') else str(tc_b)
    tw_a = TIMING_WINDOW.get(tc_a_str, 0.30)
    tw_b = TIMING_WINDOW.get(tc_b_str, 0.30)

    # 各子选项的spell_speed由效果文本和卡牌类型决定
    # 此处使用简化的缺省值（通常SS1），实际spell_speed在effect层聚合
    ss_a = 2 if card and card.card_type in (CardType.TRAP, CardType.SPELL) else 1
    ss_b = ss_a

    return AlternativeTrigger(
        triggers=[
            TriggerOption(
                trigger_condition=tc_a_str,
                timing_window=tw_a,
                spell_speed=ss_a,
                has_self_constraint='这张卡' in option_a,
            ),
            TriggerOption(
                trigger_condition=tc_b_str,
                timing_window=tw_b,
                spell_speed=ss_b,
                has_self_constraint='这张卡' in option_b,
            ),
        ],
        relation=TriggerRelation.OR
    )


# ===== 效果文本分段辅助 =====

def parse_effect_parts(eff: Effect, text: str):
    """§2.6规则4-10: 效果文本分段边界情况
    
    P45新增·GAP-18修复: cost/effect边界无"才能发动"歧义处理
    - 若文本含"丢弃N张手卡，那之后..."且无"才能发动" → "丢弃"是effect的一部分，不计为cost
    - 判定流程：先检测"才能发动"定位cost/effect边界 → 若无"才能发动" → 整段视为effect
    - 若有"丢弃"+"那之后/再"+"可以"→检测"可以"前的"才能发动"→若无→整段effect
    """
    # 规则4: '才能发动'分割
    if '才能发动' in text:
        parts = text.split('才能发动', 1)
        eff.condition_text = parts[0]
        eff.effect_text = parts[1] if len(parts) > 1 else ''
        if '把' in parts[0] and re.search(r'(?:送去墓地|解放|除外|丢弃|回到手卡|取除)', parts[0]):
            eff.cost_text = parts[0]
        if '那之后' in eff.effect_text and '可以' in eff.effect_text:
            # §2.6规则5a/规则10: "那之后，可以"——后段可选效果拆分
            parts = re.split(r'那之后[,，]可以', eff.effect_text, maxsplit=1)
            if len(parts) == 2:
                eff.effect_text = parts[0].strip()
                eff.optional_effect_text = parts[1].strip()
    # 规则6: '的场合，'/'的场合发动'分割（无才能发动时）
    # 现代文本格式：'的场合发动。'（无逗号模式，如翻转效果/旧卡）
    # P??-FIX: 当文本以"只要"开头（持续/永续效果）时跳过分割，
    # 因为"的场合"在永续效果中是条件性修正子句，不是发动条件/效果边界
    elif not text.startswith('只要') and (m := re.match(r'(.+?)的(?:场合|时)(?:[，,]\s*|\s*发动[。.]?\s*)(.+)', text)):
        eff.condition_text = m.group(1)
        eff.effect_text = m.group(2)
    else:
        eff.effect_text = text
    # P45新增·GAP-18修复: 无"才能发动"且含"丢弃"+"那之后/再"+"可以" → 整段视为effect
    if '才能发动' not in text and '丢弃' in text and ('那之后' in text or '再' in text) and '可以' in text:
        # 检查"可以"之前是否有"才能发动"
        can_pos = text.find('可以')
        pre_can = text[:can_pos] if can_pos >= 0 else ''
        if '才能发动' not in pre_can:
            # 确认无cost边界 → 整段视为effect，使用特殊标记指示不计cost
            eff.cost_text = 'GAP18_NO_COST'  # 特殊标记：明确无cost
