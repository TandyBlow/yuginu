"""
parser/scope_extractor.py — 作用域条件提取
从卡片效果文本中提取 ScopeCondition 列表。
"""

import re
from typing import List, Optional, Set
from model.card import Card, ScopeCondition, ScopeGroup


# ===== Scope 提取正则库（简体中文 + 英文 + 日文）=====

RACE_PATTERNS = [
    r'([\u4e00-\u9fff]+)族',                              # 中文：雷族/龙族/战士族
    r'([A-Z][a-z]+(?:-Type)?)',                             # 英文：Dragon/Thunder/Warrior
    r'([\u30a0-\u30ff]+)族',                               # 日文：ドラゴン族
]

ATTRIBUTE_PATTERNS = [
    r'([光暗地水炎风神])属性',                              # 中文：光属性
    r'(LIGHT|DARK|EARTH|WATER|FIRE|WIND|DIVINE)',          # 英文
    r'(光|闇|地|水|炎|風|神)属性',                          # 日文
]

LEVEL_PATTERNS = [
    r'等级(\d+)',                                          # 中文
    r'[Ll]evel\s*(\d+)',                                   # 英文
    r'レベル(\d+)',                                        # 日文
]

ARCHETYPE_PATTERNS = [
    r'「([^」]+)」',                                        # 中文：字段名在「」中
    r'"([^"]+)"',                                         # 英文
    r'「([^」]+)」',                                        # 日文
]

# === P35新增：Scope 提取正则（供 extract_scopes_from_part 逐类型提取使用）===
ABILITY_PATTERNS = [
    r'(?<=族)(调整|二重|灵魂|反转|卡通|同盟)',   # 紧接"族"后的能力标签（如"战士族调整"）
    r'(调整|二重|灵魂|反转|卡通|同盟)(?:怪兽|调整)', # 独立出现（如"调整怪兽"）
    r'^(调整|二重|灵魂|反转|卡通|同盟)$',    # 独立词（边界情况）
]
CARD_TYPE_PATTERNS = [
    r'(魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡|怪兽)',
]
MONSTER_CARD_TYPE_PATTERNS = [
    r'(融合怪兽|同调怪兽|超量怪兽|链接怪兽|仪式怪兽|通常怪兽|效果怪兽)',
]
SUMMON_TYPE_PATTERNS = [
    r'(特殊召唤的怪兽|通常召唤的怪兽)',
]
BATTLE_POSITION_PATTERNS = [
    r'里侧守备表示',      # 最窄→优先检测
    r'表侧守备表示',
    r'表侧攻击表示',
    r'守备表示',          # 宽泛→回退
    r'攻击表示',          # 最宽→最后检测
]
CONTROL_PATTERNS = [
    r'(自己场上|对方场上|自己场上的|对方场上的)',
]

COMPOSITE_SCOPE_PATTERN = r'([·\u30fb].+?)怪兽'

def _detect_negation_in_context(text: str, match_end: int) -> bool:
    """检测 RACE/ATTRIBUTE 匹配位置附近是否有"以外/之外"否定修饰。

    典型模式：
    - "念动力族以外的" → 排除念动力族 → NEQ
    - "光属性以外的"  → 排除光属性 → NEQ
    - "天使族以外的场上" → 排除天使族 → NEQ

    检测范围：匹配结束位置前后 8 字符内出现"以外/之外"。
    """
    window_start = max(0, match_end - 2)
    window_end = min(len(text), match_end + 8)
    window = text[window_start:window_end]
    return bool(re.search(r'以外|之外', window))


# 量词/单位前缀——RACE_PATTERNS 的 `([一-鿿]+)族` 贪婪匹配
# 会把"1只念动力族"里的"只"吃进 RACE 名（→ "只念动力"）。提取后需剥离。
_QUANTITY_PREFIX_CHARS = set('只张枚个匹器株团群块片类种')


def _strip_quantity_prefix(value: str) -> str:
    """剥离 RACE/ATTRIBUTE value 前的量词字符（如"只念动力"→"念动力"）。"""
    v = value
    while v and v[0] in _QUANTITY_PREFIX_CHARS:
        v = v[1:]
    return v


def _build_race_or_attr(scope_type: str, raw_value: str, text: str, match_end: int) -> ScopeCondition:
    """构造 RACE/ATTRIBUTE ScopeCondition：剥离量词前缀 + 检测以外否定。"""
    value = _strip_quantity_prefix(raw_value)
    op = "NEQ" if _detect_negation_in_context(text, match_end) else "EQ"
    return ScopeCondition(scope_type=scope_type, value=value, operator=op)


# ScopeGroup 对应 spec §3.1 的 ScopeGroup 类，定义于 model/card.py

def extract_scope(text: str, card: Card) -> List[List[ScopeCondition]]:
    """从文本中提取作用域条件（§3.1）"""
    scopes = []
    primary = []

    # SELF_ONLY — 触发条件主语不应污染效果scope
    is_passive_aura = bool(re.search(r'(?:只要|若)(?:这张卡|此卡).{0,30}(?:存在|限).{0,10}(?:自己|对方|场上)', text))
    if not is_passive_aura:
        # 检测"这张卡"是否为触发条件的主语（被/送去/除外/解放/作为素材/回到）
        is_trigger_subject = bool(re.search(
            r'(?:这张卡|此卡).{0,15}(?:被|送去|除外|解放|作为|回到|成为|召唤|特殊召唤|反转)', text))
        if re.search(r'(?:这张卡|此卡)(?:自身|本身)', text):
            primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.name))
        elif re.search(r'(?:这张卡|此卡)', text) and '对方' not in text[:20] and '场上的' not in text[:20]:
            # 仅当"这张卡"不是触发主语时才添加SELF_ONLY
            if not is_trigger_subject:
                primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.name))

    # EXACT_NAME — 字段引用(名字带有「XX」)不应同时加EXACT_NAME
    archetype_ref_names: Set[str] = set()
    archetype_keywords = ['字段', '卡名带有', '名字带有']
    for kw in archetype_keywords:
        if kw in text:
            for m in re.finditer(r'「([^」]+)」', text):
                archetype_ref_names.add(m.group(1))
                primary.append(ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))

    # EXACT_NAME — 仅当「名称」不是字段引用时才添加
    # P56-FIX-4修复：「XX」怪兽/「XX」卡=字段引用，不是精确卡名
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        if name != card.name and name not in archetype_ref_names:
            # 检查后面是否紧跟"怪兽"/"卡" → 字段引用
            after = text[m.end():m.end()+5]
            if re.match(r'(?:怪兽|卡|魔法|陷阱)', after):
                # 「XX」怪兽 / 「XX」卡 = 字段引用，非精确卡名
                if name not in archetype_ref_names:
                    archetype_ref_names.add(name)
                    # 区分ARCHETYPE_CARD（"字段卡"含魔陷） vs ARCHETYPE_MONSTER（"字段怪兽"仅怪兽）
                    if re.match(r'卡(?!组|片)', after):
                        # 「XX」卡 → ARCHETYPE_CARD（含怪兽+魔法+陷阱，范围更广）
                        primary.append(ScopeCondition(scope_type="ARCHETYPE_CARD", value=name))
                    elif re.match(r'怪兽', after):
                        # 「XX」怪兽 → ARCHETYPE_MONSTER（仅字段怪兽，范围较窄）
                        primary.append(ScopeCondition(scope_type="ARCHETYPE_MONSTER", value=name))
                    else:
                        # 「XX」魔法 / 「XX」陷阱 等 → 保持ARCHETYPE通用
                        primary.append(ScopeCondition(scope_type="ARCHETYPE", value=name))
            else:
                primary.append(ScopeCondition(scope_type="EXACT_NAME", value=name))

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

    # CARD_TYPE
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

    # P55-ARCH-1: LINK_STATE scope条件——"连接状态"/"互相连接状态"/"额外连接状态"
    if re.search(r'连接状态', text):
        if re.search(r'互相连接', text):
            primary.append(ScopeCondition(scope_type="LINK_STATE", value="MUTUAL_LINKED"))
        elif re.search(r'额外连接', text):
            primary.append(ScopeCondition(scope_type="LINK_STATE", value="EXTRA_LINKED"))
        else:
            primary.append(ScopeCondition(scope_type="LINK_STATE", value="LINKED"))

    # P28-ISSUE-2: SPATIAL scope条件——空间位置约束
    if re.search(r'(?:作为)?这张卡所连接区(?:的(?:自己|对方)场上)?', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="LINKED_ZONE"))
    elif re.search(r'(?:这张卡|此卡)的连接端的?', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="LINK_ARROW_POINTS_TO"))
    if re.search(r'(?:和|与)这张卡相同纵列', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="SAME_COLUMN"))
    if re.search(r'相邻(?:的)?区域', text):
        primary.append(ScopeCondition(scope_type="SPATIAL", value="ADJACENT_ZONE"))

    # P28-ISSUE-2: ZONE scope条件——区域类型约束
    if re.search(r'(?:主要|主)怪兽(?:卡)?区域', text):
        primary.append(ScopeCondition(scope_type="ZONE", value="MAIN_MONSTER_ZONE"))
    if re.search(r'额外怪兽(?:卡)?区域', text):
        primary.append(ScopeCondition(scope_type="ZONE", value="EXTRA_MONSTER_ZONE"))
    if re.search(r'灵摆(?:卡)?区域', text):
        primary.append(ScopeCondition(scope_type="ZONE", value="PENDULUM_ZONE"))

    # P56-ARCH-1: SUMMON_ORIGIN scope条件
    if re.search(r'从额外卡组特殊召唤的怪兽', text):
        primary.append(ScopeCondition(scope_type="SUMMON_ORIGIN", value="FROM_EXTRA_DECK"))
    if re.search(r'从手卡特殊召唤的怪兽', text):
        primary.append(ScopeCondition(scope_type="SUMMON_ORIGIN", value="FROM_HAND"))
    if re.search(r'仪式召唤的怪兽', text):
        primary.append(ScopeCondition(scope_type="SUMMON_ORIGIN", value="RITUAL_SUMMONED"))

    # P30-GAP-4: BATTLE_REFERENCE 战斗上下文指代 ScopeCondition 类型
    # 战斗触发（ON_DAMAGE_STEP / ON_BATTLE_DESTROYED 等）的效果文本中检测战斗参战指代
    # 文本模式：「那只自己怪兽」「那只怪兽」「进行战斗的那只怪兽」「那只此怪兽」
    if re.search(r'(?:进行战斗的)?那只(?:自己|此)?怪兽', text):
        primary.append(ScopeCondition(scope_type="BATTLE_REFERENCE", value="BATTLE_PARTICIPANT"))
    # P49-FIX-9扩展：「那1只破坏的怪兽」「那1只被破坏的怪兽」
    if re.search(r'那1只(?:被)?破坏的怪兽', text):
        primary.append(ScopeCondition(scope_type="BATTLE_REFERENCE", value="BATTLE_DESTROYED_TARGET"))

    # P52/G0: CHAIN_REFERENCE 连锁上下文指代 ScopeCondition 类型
    # 文本模式：「那个效果」→ TRIGGERING_EFFECT；「那个效果连锁的卡的效果」→ PREVIOUS_CHAIN_LINK
    # 「那张(魔法卡|陷阱卡|怪兽|卡)」→ 根据上下文消歧
    if re.search(r'那个效果连锁的(?:卡的效果|那张卡)', text):
        primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="PREVIOUS_CHAIN_LINK"))
    elif re.search(r'那个效果', text):
        primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="TRIGGERING_EFFECT"))
    if re.search(r'那张(?:魔法卡|陷阱卡|怪兽|卡)', text):
        # 默认 TRIGGERING_EFFECT，若前文含「连锁」则消歧为 PREVIOUS_CHAIN_LINK
        if re.search(r'连锁.{0,20}那张', text):
            primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="PREVIOUS_CHAIN_LINK"))
        else:
            primary.append(ScopeCondition(scope_type="CHAIN_REFERENCE", value="TRIGGERING_EFFECT"))

    if not scopes and primary:
        scopes.append(primary)

    return scopes if scopes else []


def extract_scopes(effect_text: str, card: Optional[Card] = None) -> List[ScopeGroup]:
    """
    extract_scopes — spec §3.1 作用域提取（OR分割封装）

    与 extract_scope 功能相同，但额外处理「或者」OR语义分割。
    若 effect_text 含「或者」，则分割为多个 ScopeGroup（OR 语义）；
    否则直接委托给 extract_scopes_from_part。

    返回 List[ScopeGroup]（组间OR，组内AND）。
    """
    # 先检查是否有 OR 语义
    if '或者' not in effect_text:
        scopes = extract_scopes_from_part(effect_text)
        return [ScopeGroup(scopes=scopes)] if scopes else [ScopeGroup(scopes=[])]

    # 检测「或者」是否位于「」字段引用内部（如「A或者B」是字段名的一部分，非OR语义）
    # 简单检测：若「或者」两侧有「」引用，则可能是字段名的一部分
    parts = re.split(r'(?<=[^」])或者(?=[^「])', effect_text)
    if len(parts) <= 1:
        # 「或者」可能在字段引用内部，按单一段落处理
        scopes = extract_scopes_from_part(effect_text)
        return [ScopeGroup(scopes=scopes)] if scopes else [ScopeGroup(scopes=[])]

    groups: List[ScopeGroup] = []
    for part in parts:
        part = part.strip()
        if part:
            scopes = extract_scopes_from_part(part)
            if scopes:
                groups.append(ScopeGroup(scopes=scopes))
    return groups if groups else [ScopeGroup(scopes=[])]


def extract_scopes_from_part(text: str) -> List[ScopeCondition]:
    """
    extract_scopes_from_part — spec §3.1 OR分割子段处理

    对单段文本逐类型提取 scope 条件列表（段内AND）。
    由 extract_scopes 在「或者」分割后调用。
    实现 spec ygo_card_scoring_framework.md §3.1 步骤1-10。
    """
    scopes: List[ScopeCondition] = []

    # 1. 提取种族
    for pattern in RACE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(_build_race_or_attr("RACE", match.group(1), text, match.end()))
            break

    # 1.5 提取能力标签（调整/二重/灵魂/反转/卡通/同盟）
    for pattern in ABILITY_PATTERNS:
        match = re.search(pattern, text)
        if match:
            ab_value = match.group(1)
            # 排除假阳性："调整"出现在种族名中（如"雷族调整"→ABILITIY="TUNER"）
            # 简单策略：检查匹配时是否紧跟在"族"字后面
            # 或独立出现（如"调整怪兽"）
            scopes.append(ScopeCondition(scope_type="ABILITY", value=ab_value))
            break

    # 2. 提取属性
    for pattern in ATTRIBUTE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(_build_race_or_attr("ATTRIBUTE", match.group(1), text, match.end()))
            break

    # 3. 提取等级（精确等级）
    for pattern in LEVEL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="LEVEL", value=match.group(1)))
            break

    # 4. 提取字段（区分ARCHETYPE_CARD vs ARCHETYPE_MONSTER）
    for pattern in ARCHETYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 区分"字段卡" vs "字段怪兽"
            if re.search(r'卡(?!组|片)', text[match.end():]):  # 匹配"字段+卡"
                # 但需排除"字段卡组"等假阳性
                if not re.search(r'卡组|卡片|卡片效果', text[match.end():]):
                    scopes.append(ScopeCondition(scope_type="ARCHETYPE_CARD", value=match.group(1)))
                else:
                    scopes.append(ScopeCondition(scope_type="ARCHETYPE_MONSTER", value=match.group(1)))
            else:
                scopes.append(ScopeCondition(scope_type="ARCHETYPE_MONSTER", value=match.group(1)))
            break

    # 5. 提取卡片类型（魔法/陷阱/怪兽）
    for pattern in CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="CARD_TYPE", value=match.group(1)))
            break

    # 6. 提取怪兽卡类型（融合/同调/超量/链接/仪式/通常/效果）
    for pattern in MONSTER_CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="MONSTER_CARD_TYPE", value=match.group(1)))
            break

    # 7. 提取召唤方式类型（特殊召唤的/通常召唤的）
    for pattern in SUMMON_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="SUMMON_TYPE", value=match.group(1)))
            break

    # 8. 提取表示形式（攻击表示/守备表示等）
    for pattern in BATTLE_POSITION_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 值映射（P35 BATTLE_POSITION子类型映射）
            raw_val = match.group(0)  # 使用完整匹配（模式无捕获组）
            pos_map = {
                '攻击表示': 'FACEUP_ATTACK',
                '表侧攻击表示': 'FACEUP_ATTACK',
                '守备表示': 'ANY_DEFENSE',
                '表侧守备表示': 'FACEUP_DEFENSE',
                '里侧守备表示': 'FACEDOWN_DEFENSE',
            }
            scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value=pos_map.get(raw_val, raw_val)))
            break

    # 9. 提取控制者（自己/对方）
    for pattern in CONTROL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            ctrl_val = match.group(1)
            scopes.append(ScopeCondition(scope_type="CONTROL", value=ctrl_val))
            break

    return scopes
