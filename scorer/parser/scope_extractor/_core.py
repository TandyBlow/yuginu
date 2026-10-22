"""_core — 由 scope_extractor.py 拆出"""


import re
from typing import List
from model.card import Card, ScopeCondition
from ._patterns import RACE_PATTERNS, ATTRIBUTE_PATTERNS, LEVEL_PATTERNS, SUMMON_TYPE_PATTERNS, BATTLE_POSITION_PATTERNS, CONTROL_PATTERNS
from ._helpers import _build_race_or_attr
from ._identity import _extract_identity_scopes
from ._extended import _extract_extended_scopes

def extract_scope(text: str, card: Card) -> List[List[ScopeCondition]]:
    """从文本中提取作用域条件（§3.1）"""
    scopes = []
    primary = []

    primary.extend(_extract_identity_scopes(text, card))

    # RACE
    for pat in RACE_PATTERNS:
        m = re.search(pat, text)
        if m:
            primary.append(_build_race_or_attr("RACE", m.group(1), text, m.end()))
            break

    # ATTRIBUTE
    for pat in ATTRIBUTE_PATTERNS:
        m = re.search(pat, text)
        if m:
            primary.append(_build_race_or_attr("ATTRIBUTE", m.group(1), text, m.end()))
            break
    else:
        # 动态属性限定：如"相同属性的怪兽"——属性值跟随卡自身，非固定枚举
        # 产空 value 的 ATTRIBUTE scope，下游 SYN 通配（_scope_match.py:37 hit=True）
        if re.search(r'属性相同|相同属性', text):
            primary.append(ScopeCondition(scope_type="ATTRIBUTE", value=""))

    # LEVEL
    for pat in LEVEL_PATTERNS:
        m = re.search(pat, text)
        if m:
            primary.append(ScopeCondition(scope_type="LEVEL_EXACT", value=m.group(1)))
            break
    else:
        # 原兜底逻辑：中文等级范围匹配
        if '星' in text:
            star_m = re.search(r'(\d+)星(以上|以下|的)?', text)
            if star_m:
                lv = int(star_m.group(1))
                suffix = star_m.group(2) or ''
                if '以上' in suffix:
                    primary.append(ScopeCondition(scope_type="LEVEL_RANGE", value={"min": lv, "max": None}))
                elif '以下' in suffix:
                    primary.append(ScopeCondition(scope_type="LEVEL_RANGE", value={"min": None, "max": lv}))
                else:
                    primary.append(ScopeCondition(scope_type="LEVEL_EXACT", value=str(lv)))

    # MONSTER_CARD_TYPE
    card_type_m = re.search(r'(仪式|融合|同调|超量|链接|灵摆|通常)(?:怪兽|召唤)', text)
    if card_type_m:
        type_map = {'仪式': 'RITUAL', '融合': 'FUSION', '同调': 'SYNCHRO', '超量': 'XYZ',
                    '链接': 'LINK', '灵摆': 'PENDULUM', '通常': 'NORMAL'}
        primary.append(ScopeCondition(scope_type="MONSTER_CARD_TYPE_SINGLE",
                                      value=type_map.get(card_type_m.group(1), card_type_m.group(1))))

    # ABILITY
    # §3.1/P41-2: 正则匹配(调整|二重|灵魂|反转|卡通|同盟)，消歧后提取为ABILITY ScopeCondition
    ability_keywords = ['调整', '二重', '灵魂', '反转', '卡通', '同盟']
    ability_map = {'调整': 'TUNER', '二重': 'GEMINI', '灵魂': 'SPIRIT',
                   '反转': 'FLIP', '卡通': 'TOON', '同盟': 'UNION'}
    for kw in ability_keywords:
        for m in re.finditer(re.escape(kw), text):
            pos = m.start()
            # 检查是否在种族名中（如"调整"不是种族名后缀）
            race_names = ['龙族', '战士族', '魔法师族', '天使族', '恶魔族', '不死族',
                          '机械族', '水族', '炎族', '岩石族', '鸟兽族', '植物族',
                          '昆虫族', '雷族', '兽族', '兽战士族', '恐龙族', '鱼族',
                          '海龙族', '爬虫类族', '念动力族', '幻龙族', '电子界族',
                          '幻神兽族', '创造神族', '幻想魔族']
            in_race = any(rn.endswith(kw) for rn in race_names)
            if in_race:
                continue

            # 灵魂专用消歧（P41-2）
            if kw == '灵魂':
                before = text[max(0, pos-6):pos]
                after = text[pos+2:pos+6]
                if re.match(r'[的降神]', after) or before.endswith('灵魂鸟'):
                    continue
                if after.startswith('鸟'):
                    continue
                if after.startswith('怪兽'):
                    primary.append(ScopeCondition(scope_type="ABILITY", value="SPIRIT"))
                    continue
                if after and after[0] not in ('怪', '调', '反'):
                    found_in_ref = False
                    for ref_m in re.finditer(r'「([^」]*)', text):
                        if kw in ref_m.group(1):
                            found_in_ref = True
                            break
                    if found_in_ref:
                        continue
            # 通用匹配：提取为ABILITY
            primary.append(ScopeCondition(scope_type="ABILITY",
                                          value=ability_map.get(kw, kw)))
            break  # 每类只匹配一次

    # ATK_RANGE
    atk_m = re.search(r'攻击力(\d+)以上', text)
    if atk_m:
        primary.append(ScopeCondition(scope_type="ATK_RANGE", value=atk_m.group(1)))

    # CARD_TYPE：「魔法·陷阱」熔断形式拆双类型（原仅落 TRAP，SPELL 丢失）
    if re.search(r'魔法\s*[·・与和]\s*陷阱', text):
        primary.append(ScopeCondition(scope_type="CARD_TYPE", value="SPELL"))
        primary.append(ScopeCondition(scope_type="CARD_TYPE", value="TRAP"))
    else:
        if re.search(r'魔法卡', text):
            primary.append(ScopeCondition(scope_type="CARD_TYPE", value="SPELL"))
        if re.search(r'陷阱卡', text):
            primary.append(ScopeCondition(scope_type="CARD_TYPE", value="TRAP"))
    if re.search(r'怪兽卡|怪兽', text) and not any(s.scope_type == "CARD_TYPE" for s in primary):
        primary.append(ScopeCondition(scope_type="CARD_TYPE", value="MONSTER"))

    # P35新增：SUMMON_TYPE 召唤类型约束
    for pattern in SUMMON_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            primary.append(ScopeCondition(scope_type="SUMMON_TYPE", value=match.group(1)))
            break

    # P35新增：BATTLE_POSITION 表示形式约束
    for pattern in BATTLE_POSITION_PATTERNS:
        match = re.search(pattern, text)
        if match:
            raw_val = match.group(0)  # 使用完整匹配（模式无捕获组）
            # 值映射（P35 BATTLE_POSITION子类型映射）：
            # "攻击表示" / "表侧攻击表示" → FACEUP_ATTACK
            # "守备表示" → ANY_DEFENSE（含表侧+里侧守备）
            # "表侧守备表示" → FACEUP_DEFENSE
            # "里侧守备表示" → FACEDOWN_DEFENSE
            pos_map = {
                '攻击表示': 'FACEUP_ATTACK',
                '表侧攻击表示': 'FACEUP_ATTACK',
                '守备表示': 'ANY_DEFENSE',
                '表侧守备表示': 'FACEUP_DEFENSE',
                '里侧守备表示': 'FACEDOWN_DEFENSE',
            }
            primary.append(ScopeCondition(scope_type="BATTLE_POSITION", value=pos_map.get(raw_val, raw_val)))
            break

    # P35新增：CONTROL 控制者约束
    for pattern in CONTROL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            ctrl_val = match.group(1)
            # 消歧：排除字段名内的「自己」「对方」（如「自己モンスターゾーン」等非控制者语义）
            # 简单策略：仅在「场上的」「的怪兽」「的卡」等语境匹配
            context_ok = bool(re.search(r'场上的.{0,5}' + re.escape(ctrl_val), text) or
                             re.search(re.escape(ctrl_val) + r'.{0,5}(?:怪兽|卡)', text))
            if context_ok:
                primary.append(ScopeCondition(scope_type="CONTROL", value=ctrl_val))
                break

    # self_excluded检测
    if re.search(r'(?:这张卡|此卡)以外', text):
        for s in primary:
            s.self_excluded = True

    primary.extend(_extract_extended_scopes(text))

    if not scopes and primary:
        scopes.append(primary)

    return scopes if scopes else []
