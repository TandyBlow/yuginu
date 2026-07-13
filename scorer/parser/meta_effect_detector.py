"""
parser/meta_effect_detector.py — 元效果类型检测（P54-ARCH-1 / P57-FIX-3）

§2.3.2 规范：检测赋予他者属性的PASSIVE_META_GRANT效果，
确定具体的meta_effect_type并提取affected_scope。
"""

import re
from model.card import MetaEffectType, ScopeCondition


def detect_passive_meta_grant(effect_text: str) -> tuple[MetaEffectType | None, list[ScopeCondition], str]:
    """检测效果文本中的"赋予他者属性"模式，返回(meta_type, affected_scope, target_type)

    §2.3.3规范实现。区分"自身属性修改"的PASSIVE和"赋予他者属性"的PASSIVE_META_GRANT。

    返回:
        meta_type: 元效果类型枚举，None=非元效果
        affected_scope: 被影响卡的范围条件列表
        target_type: 赋予的属性类型字符串（用于后续价值计算）
    """
    if not effect_text:
        return None, [], ""

    # 模式1：自己场上/墓地的[scope]怪兽发动的效果变成[属性]
    m = re.search(r'自己(?:场上|墓地)的(.+?)怪兽发动的效果变[成为](.+?)[。．.]', effect_text)
    if m:
        scope_desc = m.group(1).strip()
        property_desc = m.group(2).strip()
        location = "FIELD" if '场上' in effect_text else "GY"
        scope = _parse_scope_from_desc(scope_desc, location)
        meta_type, target_type = _classify_property(property_desc)
        return meta_type, scope, target_type

    # 模式2：只要这张卡在[区域]存在，自己场上的[scope]怪兽[获得属性]
    m = re.search(r'自己场上的(.+?)怪兽(?:不?会?)(?:成为|被)(.+?)[。．.]', effect_text)
    if m:
        scope_desc = m.group(1).strip()
        property_desc = m.group(2).strip()
        scope = _parse_scope_from_desc(scope_desc, "FIELD")
        meta_type, target_type = _classify_property(property_desc)
        return meta_type, scope, target_type

    # 模式3：自己场上的[scope]怪兽的攻击力·守备力上升[数值]
    m = re.search(r'自己场上的(.+?)怪兽的攻击力(?:·守备力)?(?:上升|下降)(\d+)', effect_text)
    if m:
        scope_desc = m.group(1).strip()
        scope = _parse_scope_from_desc(scope_desc, "FIELD")
        return MetaEffectType.META_ATK_DEF_AURA, scope, "ATK_DEF"

    # 模式4：自己场上的[scope]怪兽发动的效果不会被无效化
    m = re.search(r'自己场上的(.+?)怪兽发动的效果不会被无效', effect_text)
    if m:
        scope_desc = m.group(1).strip()
        scope = _parse_scope_from_desc(scope_desc, "FIELD")
        return MetaEffectType.META_NEGATION_IMMUNITY_GRANT, scope, "NEGATION_IMMUNITY"

    # 模式5（P57-FIX-3）：以[scope]卡为对象的效果发动时可以无效
    m = re.search(r'以这张卡以外的自己场上的「([^」]+)」卡为对象发动的效果(?:可以)?无效', effect_text)
    if m:
        arch_name = m.group(1)
        scope = [ScopeCondition(scope_type="ARCHETYPE", value=arch_name),
                 ScopeCondition(scope_type="LOCATION", value="FIELD"),
                 ScopeCondition(scope_type="SELF_EXCLUDED", value="true")]
        return MetaEffectType.META_COUNTER_PROTECTION, scope, "COUNTER"

    # 模式6：以自己场上的[scope]为对象的怪兽的效果·魔法·陷阱卡发动时可以无效
    m = re.search(r'以自己场上的(.+?)卡为对象(?:的|发动的)效果(?:可以)?无效', effect_text)
    if m:
        scope_desc = m.group(1).strip()
        scope = _parse_scope_from_desc(scope_desc, "FIELD")
        return MetaEffectType.META_COUNTER_PROTECTION, scope, "COUNTER"

    # 模式7（§2.3.2.1 SYNC）：spell_speed降级——不能对应这张卡的效果发动把效果发动
    # 示例："不能对应这张卡的效果的发动把效果发动"、"不能对应这个效果把效果发动"
    # 反制类效果将其他卡效果从SS2降为SS1（在连锁中无法响应）
    if re.search(r'不能对应.{0,15}发动', effect_text):
        scope = [ScopeCondition(scope_type="LOCATION", value="FIELD"),
                 ScopeCondition(scope_type="OPPONENT_ONLY", value="true")]
        return MetaEffectType.META_SPELL_SPEED_DOWNGRADE, scope, "SPELL_SPEED"

    return None, [], ""


def _parse_scope_from_desc(desc: str, location: str) -> list[ScopeCondition]:
    """从中文scope描述解析为ScopeCondition列表"""
    scopes = []
    desc = desc.strip()

    # 连接怪兽
    if '连接' in desc or '链接' in desc:
        scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="LINK"))
    # 字段
    ar_m = re.search(r'「([^」]+)」', desc)
    if ar_m:
        scopes.append(ScopeCondition(scope_type="ARCHETYPE", value=ar_m.group(1)))
    # 种族
    for race in ['龙族', '魔法师族', '战士族', '机械族', '恶魔族', '天使族', '不死族',
                 '水族', '炎族', '兽族', '鸟兽族', '恐龙族', '昆虫族', '植物族',
                 '岩石族', '雷族', '鱼族', '海龙族', '爬虫类族', '念动力族', '幻龙族',
                 '电子界族', '幻神兽族', '创造神族', '兽战士族']:
        if race in desc:
            scopes.append(ScopeCondition(scope_type="RACE", value=race))
            break
    # 属性
    for attr in ['光', '暗', '地', '水', '炎', '风', '神']:
        if attr + '属性' in desc or (len(desc) == 1 and desc == attr):
            scopes.append(ScopeCondition(scope_type="ATTRIBUTE", value=attr))
            break
    # 位置
    scopes.append(ScopeCondition(scope_type="LOCATION", value=location))

    if not scopes:
        scopes.append(ScopeCondition(scope_type="SELF_AND_OWN_MONSTERS", value=""))

    return scopes


def _classify_property(property_desc: str) -> tuple[MetaEffectType, str]:
    """根据属性描述确定元效果类型"""
    p = property_desc.strip()

    if '对方回合也能发动' in p or '变成.*回合.*发动' in p:
        return MetaEffectType.META_SPELL_SPEED_UPGRADE, "SPELL_SPEED"
    if '不会成为' in p or '不能成为' in p:
        return MetaEffectType.META_PROTECTION_GRANT, "PROTECTION"
    if '不会被无效' in p:
        return MetaEffectType.META_NEGATION_IMMUNITY_GRANT, "NEGATION_IMMUNITY"
    if '上升' in p or '下降' in p:
        return MetaEffectType.META_ATK_DEF_AURA, "ATK_DEF"
    if '不会被战斗' in p or '不会被效果' in p:
        return MetaEffectType.META_PROTECTION_GRANT, "PROTECTION"
    if '可以在' in p and ('回合' in p or '阶段' in p):
        return MetaEffectType.META_ACTIVATION_TIMING_EXPAND, "TIMING"

    # 默认：激活时机扩展
    return MetaEffectType.META_ACTIVATION_TIMING_EXPAND, "TIMING"
