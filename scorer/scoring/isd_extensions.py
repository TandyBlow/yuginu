"""
scoring/isd_extensions.py — ISD扩展：仪式双通道、Token闭环、二重/同盟双态
"""

import re

from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect
from utils import clamp


def ritual_spell_accessibility(card: Card, deck: list[Card]) -> float:
    """
    仪式魔法可达性 (spec §4.1.1 Ritual Monster ISD / ritual_spell_accessibility):
    根据 ritual_spell_required 的格式分3个分支计算。
    返回 [0.0, 1.0] 之间的可达性值。
    """
    required = card.ritual_spell_required
    if not required:
        # 分支3: 未提取到仪式魔法需求 → 回退扫描D中任意仪式魔法
        any_ritual_spell = any(
            other.card_type == CardType.SPELL and '仪式' in other.name
            for other in deck
        )
        return 0.3 if any_ritual_spell else 0.0

    if required.startswith('ARCHETYPE:'):
        # 分支2: 'ARCHETYPE:字段名' 格式
        archetype_field = required[len('ARCHETYPE:'):]
        matching_in_deck = [
            other for other in deck
            if other.card_type == CardType.SPELL
            and archetype_field in other.archetypes
            and '仪式' in other.name
        ]
        ratio = len(matching_in_deck) / 1.0  # 至少1张即满足
        return min(1.0, ratio)

    # 分支1: 具体卡名（默认）
    # 扫描D中是否有该卡名的仪式魔法
    exact_match = any(
        required in other.name
        and other.card_type == CardType.SPELL
        for other in deck
    )
    if exact_match:
        accessibility = 1.0
    else:
        accessibility = 0.0

    # 检索加成: D中是否有能检索该仪式魔法的卡
    # SEARCH 原子涵盖该卡名或字段
    has_searcher = any(
        other.name != card.name
        for other in deck
        for eff in other.effects
        for a in eff.atoms
        if a.type.startswith('SEARCH') and (
            required in str(a.target or '') or
            any(required in str(sg) for sg in (a.scopes_groups or []))
        )
    )
    if has_searcher and accessibility > 0:
        accessibility = min(1.0, accessibility + 0.5)
    elif has_searcher and accessibility == 0:
        # 有检索但无仪式魔法（检索后可拿上手，仍算部分可用）
        accessibility = 0.3

    return accessibility


def calculate_tribute_feasibility(required_level: int, deck: list[Card]) -> float:
    """
    计算解放素材凑齐等级的可行性 (spec §4.1.1 tribute_accessibility 内部算法):
    扫描D中能提供祭品的怪兽，按等级从高到低排序，
    凑齐合计等级 ≥ required_level 所需的最小怪兽数。
    返回 [0.0, 1.0]，值越大表示越容易凑齐。
    """
    qualifying_monsters = [
        m for m in deck
        if m.level is not None and m.level >= 1
    ]
    if not qualifying_monsters:
        return 0.0

    sorted_by_level = sorted(qualifying_monsters, key=lambda m: m.level, reverse=True)
    accumulated = 0
    count = 0
    for m in sorted_by_level:
        accumulated += m.level
        count += 1
        if accumulated >= required_level:
            break

    if accumulated < required_level:
        return 0.0  # 全部怪兽凑齐也不够等级

    # 3只以下解放=容易，否则=困难
    tribute_feasibility = 1.0 if count <= 3 else 0.6
    # 密度因子：可用怪兽越多越好
    density_factor = min(1.0, len(qualifying_monsters) / 10.0)
    return tribute_feasibility * density_factor


def extract_banish_alternative_condition(ritual_text: str) -> str:
    """从仪式魔法文本中提取墓地除外替代解放的约束条件。
    如 "把自己墓地的灵魂怪兽除外" → "灵魂怪兽"
    如 "把自己墓地的1只怪兽除外" → "1只怪兽"
    """
    import re
    # Spec §4.1.1 提取正则: 作为(?:解放|祭品)的代替而?把(?:自己墓地|自己·对方墓地).{0,20}除外
    # 捕获中间的约束条件（如"灵魂怪兽"、"1只怪兽"）
    # 使用 (?<=...) lookbehind 精准定位约束开始位置
    m = re.search(
        r'作为(?:解放|祭品)的代替而?把(?:自己墓地|自己·对方墓地)的?(.{1,20})除外',
        ritual_text
    )
    if m:
        return m.group(1)
    # 回退：提取「」内的内容
    m = re.search(r'「([^」]+)」', ritual_text)
    if m:
        return m.group(1)
    # 回退：提取 '怪兽' 前面的修饰语
    m = re.search(r'把自己墓地的(.{1,20}怪兽)除外', ritual_text)
    if m:
        return m.group(1)
    return ''


def count_qualifying_monsters_in_GY(deck: list[Card], banish_scope: str) -> int:
    """统计 D 中能满足墓地除外条件的怪兽数量。
    banish_scope 如 '灵魂怪兽' 表示需要具有 SPIRIT 特性的怪兽。
    """
    if not banish_scope:
        return 0
    scope_lower = banish_scope.lower()
    count = 0
    for m in deck:
        if m.card_type != CardType.MONSTER:
            continue
        if m.is_spirit or m.inferred_spirit:
            if '灵魂' in scope_lower or 'spirit' in scope_lower:
                count += 1
                continue
        # 通用匹配：怪兽的字段/种族/属性匹配约束
        if scope_lower in str(m.archetypes).lower():
            count += 1
        elif m.race and scope_lower in m.race.lower():
            count += 1
    return count


def tribute_accessibility(card: Card, deck: list[Card]) -> float:
    """
    解放素材可达性 (spec §4.1.1 tribute_accessibility):
    基于 calculate_tribute_feasibility 计算单一通道（手卡·场上解放）的可达性。
    返回 [0.0, 1.0]。
    """
    required_level = card.level or 4
    return calculate_tribute_feasibility(required_level, deck)


def tribute_accessibility_by_atk_def(card: Card, deck: list[Card]) -> float:
    """
    基于ATK+DEF分布的解放素材可达性（SUMMON_RULE场景专用）。
    spec §4.1.1 line 8302-8305:
    - 扫描D中怪兽的ATK+DEF分布以估算N_expected
    - 若D中有高ATK/DEF怪兽（≥2500）→N_expected可能降低→tribute_accessibility提高
    """
    qualifying = [
        m for m in deck
        if m.card_type == CardType.MONSTER
        and (m.atk is not None or m.def_ is not None)
    ]
    if not qualifying:
        return 0.0
    
    # 按ATK+DEF总和从高到低排序
    sorted_by_stat = sorted(
        qualifying,
        key=lambda m: max(m.atk or 0, 0) + max(m.def_ or 0, 0),
        reverse=True
    )
    
    cumulative_stat = 0
    count = 0
    # 估算所需总ATK+DEF阈值（默认10000，参考万物创世龙示例）
    # 若card有COST_TRIBUTE_THRESHOLD，取其threshold_value
    threshold = 10000  # 默认阈值
    for eff in card.effects:
        for cost in eff.costs:
            if cost.type == "COST_TRIBUTE_THRESHOLD" and cost.threshold_converge is not None:
                threshold = max(threshold, cost.threshold_converge.threshold_value)
    
    for m in sorted_by_stat:
        stat = max(m.atk or 0, 0) + max(m.def_ or 0, 0)
        cumulative_stat += stat
        count += 1
        if cumulative_stat >= threshold:
            break
    
    if cumulative_stat < threshold:
        # 全部怪兽凑齐也不够阈值
        # 若D中有高ATK/DEF怪兽（≥2500）→ 部分可用
        high_stat_count = sum(
            1 for m in qualifying
            if (m.atk or 0) >= 2500 or (m.def_ or 0) >= 2500
        )
        if high_stat_count >= 3:
            return 0.4  # 有足够高攻辅助
        return 0.2
    
    # 3只以下解放=容易，否则=困难
    tribute_feasibility = 1.0 if count <= 3 else 0.6
    # 密度因子
    density_factor = min(1.0, len(qualifying) / 10.0)
    # 高ATK/DEF加成
    high_stat_ratio = sum(
        1 for m in qualifying
        if (m.atk or 0) >= 2500 or (m.def_ or 0) >= 2500
    ) / max(len(qualifying), 1)
    high_stat_bonus = min(0.2, high_stat_ratio * 0.3)
    
    return min(1.0, tribute_feasibility * density_factor + high_stat_bonus)


def tribute_accessibility_dual_channel(
    card: Card, deck: list[Card], ritual_spell: Card | None = None
) -> float:
    """
    P41-5 双通道解放资源 (spec §4.1.1 tribute_accessibility_dual_channel):
    对于仪式魔法提供两条解放路径的情况，
    取两条通道的最优可达性作为 tribute_accessibility。

    参数:
        card: 仪式怪兽
        deck: 卡组
        ritual_spell: 对应的仪式魔法卡（可选，未提供则从 deck 中查找）
    """
    # === 通道A：手卡·场上怪兽解放（原逻辑） ===
    channel_A = calculate_tribute_feasibility(card.level or 4, deck)

    # === 通道B：墓地除外替代（从仪式魔法文本检测） ===
    channel_B = 0.0

    # 查找仪式魔法
    if ritual_spell is None and card.ritual_spell_required:
        for other in deck:
            if (card.ritual_spell_required in other.name
                    and other.card_type == CardType.SPELL):
                ritual_spell = other
                break

    if ritual_spell is not None:
        ritual_text = ritual_spell.desc if hasattr(ritual_spell, 'desc') else (ritual_spell.effect_text or '')
        # Spec §4.1.1 检测正则 (line 8202-8204):
        # r'(?:作为解放|作为祭品)的代替而?把.{0,20}(?:墓地|除外).{0,10}除外'
        has_banish_alternative = re.search(
            r'(?:作为解放|作为祭品)的代替而?把.{0,20}(?:墓地|除外).{0,10}除外',
            ritual_text
        ) is not None

        if has_banish_alternative:
            banish_scope = extract_banish_alternative_condition(ritual_text)
            qualifying_in_gy = count_qualifying_monsters_in_GY(deck, banish_scope)

            if qualifying_in_gy >= 1 and len(deck) > 0:
                banish_feasibility = min(1.0, qualifying_in_gy / max(1, len(deck) * 0.25))
                channel_B = banish_feasibility * 0.85

    # 双通道取max
    tribute_accessibility_val = max(channel_A, channel_B)

    # 双通道共存时的额外加成（灵活性溢价）
    if channel_A > 0 and channel_B > 0:
        tribute_accessibility_val = min(1.0, tribute_accessibility_val + 0.05)

    # P39-4: 双通道机会成本减免（spec §4.1.1 / 联动P39-4）
    # 当channel_B（墓地除外替代）可用且优于channel_A时，
    # 解放素材的机会成本降低——因墓地资源不占用通召权且已在墓地中"闲置"。
    # 减免规则：若channel_B > channel_A → opportunity_discount = max(0.75, original_discount)
    # 即机会成本惩罚最多减25%。
    # original_discount默认0.5（已应用50%折扣的中间值），
    # 使机会折扣至少提升到75%（惩罚最高减25%）。
    if channel_B > channel_A:
        original_discount = 0.5  # 默认中间折扣水平
        opportunity_discount = max(0.75, original_discount)
        # 惩罚减免增量 = opportunity_discount - original_discount
        # 最大0.25（当original=0.5时），映射到ta: 0.25×0.2=0.05
        penalty_reduction = opportunity_discount - original_discount
        ta_boost = penalty_reduction * 0.2
        tribute_accessibility_val = min(1.0, tribute_accessibility_val + ta_boost)

    return tribute_accessibility_val


def ritual_isd_adjustment(card: Card, deck: list[Card]) -> float:
    """
    仪式召唤ISD (spec §4.1.1 Ritual Monster ISD):
    ISD_ritual = clamp(3.0 + ritual_spell_accessibility × 4.0
                       + tribute_accessibility × 3.0, 1.0, 10.0)
    返回完整的 ISD 值 [0.0, 10.0]（非仪式怪兽返回 0.0）。

    spec §4.1.1（line 8262-8266）仪式魔法丢失时的兜底处理:
    若 D 中无所需仪式魔法，且 ritual_spell_required 非空
    → 该卡在 D 中不可用，ISD = 1.0（最低）。
    """
    if card.monster_type != MonsterType.RITUAL:
        return 0.0

    rsa = ritual_spell_accessibility(card, deck)
    ta = tribute_accessibility_dual_channel(card, deck)

    # P39-FIX: 仪式魔法丢失时的兜底处理
    # spec: 若 D 中无所需仪式魔法，且 ritual_spell_required 非空 → ISD = 1.0
    if rsa == 0 and card.ritual_spell_required:
        return 1.0

    isd = clamp(
        3.0
        + rsa * 4.0
        + ta * 3.0,
        1.0, 10.0
    )
    return isd


def ritual_source_restriction_multiplier(card: Card) -> float:
    """仪式素材来源受限ISD乘数 (P45-DIV-4)

    当仪式召唤的素材来源被限定为"仅场上"（而非标准"手卡·场上"）时，
    ISD额外×0.85（需场上先有怪 vs 手卡+场上双来源的标准仪式路径）。

    此修正在 ISD 计算中应用，而非在ICP的base_value中——
    素材来源限制影响的是"出场难度"而非"出场后的价值"。
    """
    if card.monster_type != MonsterType.RITUAL:
        return 1.0
    has_field_only = any(
        "只有场上" in (e.condition_text + e.effect_text) or
        re.search(r"只用自己场上", (e.condition_text + e.effect_text))
        for e in card.effects
    )
    if has_field_only:
        return 0.85  # spec: ISD额外×0.85
    return 1.0


def extract_token_level(card: Card) -> int:
    """
    P41-10: 从C的SS_TOKEN原子中提取衍生物等级。
    若C有多个SS_TOKEN原子，返回第一个有明确等级的；
    若均无明确等级，返回0。
    """
    for eff in card.effects:
        for a in eff.atoms:
            if a.type == "SS_TOKEN" and a.token_level > 0:
                return a.token_level
    return 0


def extract_token_count(card: Card) -> float:
    """
    P41-10: 从C的SS_TOKEN原子中提取衍生物生成数量。
    若C有多个SS_TOKEN原子，求和。
    """
    total = 0.0
    for eff in card.effects:
        for a in eff.atoms:
            if a.type == "SS_TOKEN":
                total += a.quantity
    return total


def token_closed_loop_bonus(card: Card, deck: list[Card]) -> float:
    """
    Token→仪式解放闭环建模 (P41-10):
    如果C有SS_TOKEN原子且生成的token有明确level，
    则检查D中的仪式怪兽和上级召唤怪兽是否能被这些token满足解放/祭品需求。
    形成"仪式出场→弹怪→结束阶段回手+生token→下回合用token再次仪式召唤"的封闭循环。
    
    返回值合并到ACC score，对应spec中的TO_score。
    """
    if card.card_type != CardType.MONSTER:
        return 0.0

    # 检查C是否有SS_TOKEN原子且token有明确等级
    generates_tokens = False
    token_level = 0
    token_count = 0.0
    for eff in card.effects:
        for a in eff.atoms:
            if a.type == "SS_TOKEN":
                generates_tokens = True
                if a.token_level > 0:
                    token_level = a.token_level
                token_count += a.quantity

    if not generates_tokens or token_level == 0:
        return 0.0

    bonus = 0.0

    # 遍历D中的仪式怪兽
    for ritual in deck:
        if ritual.monster_type != MonsterType.RITUAL:
            continue
        # 检查是否需要仪式魔法（ritual_spell_required为非空字符串=有指定仪式魔法）
        if not ritual.ritual_spell_required:
            continue
        required_level_sum = ritual.level or 0
        if required_level_sum <= 0:
            continue
        if token_level * token_count >= required_level_sum:
            closed_loop_bonus = min(1.5, (token_level * token_count) / required_level_sum * 0.8)
            # 自我闭环额外溢价：C→token→C再次出场
            if ritual.name == card.name:
                closed_loop_bonus += 0.5
            bonus += closed_loop_bonus * 0.8
            break

    # 遍历D中的上级召唤地狱怪兽（token作为祭品的通用价值）
    # spec: for each tribute_monster in D where tribute_monster.level >= 5
    for tribute_monster in deck:
        tribute_level = tribute_monster.level or 0
        if tribute_level < 5:
            continue
        if token_level * token_count >= tribute_level:
            bonus += 0.3
            break

    return bonus


def gemini_dual_state_isd(card: Card, deck: list[Card]) -> float:
    """
    二重怪兽双态ISD建模 (P45-GAP-GEMINI):
    - 通常态: 作为通常怪兽出场，低门槛
    - 效果态: 需要再度召唤（额外通召权消耗）
    """
    if not card.is_gemini:
        return 0.0
    
    # 通常态ISD基本同等级通常怪兽
    level = card.level or 4
    if level <= 4:
        normal_isd = 8.5
    elif level <= 6:
        normal_isd = 6.5
    else:
        normal_isd = 4.5
    
    # 效果态ISD = 通常态 - 再度召唤成本
    effect_isd = normal_isd - 2.0  # 额外通召权消耗
    
    # 双态取max（玩家可选择性停留于通常态）
    return max(normal_isd, effect_isd)


def union_equip_state_vul(card: Card, deck: list[Card]) -> float:
    """
    同盟怪兽装备态VUL修正 (P45-GAP-UNION):
    - 装备态留在魔陷区→不被怪兽攻击
    - 但可被魔陷去除
    """
    if not card.is_union:
        return 0.0
    
    vul_bonus = 0.0
    
    # 装备态: 免疫战斗破坏
    has_equip_ability = any(
        re.search(r"(?:当作装备卡|给.*装备|可以装备)", e.effect_text)
        for e in card.effects
    )
    if has_equip_ability:
        vul_bonus += 0.5  # 战斗免疫
        vul_bonus -= 0.3  # 魔陷区更易被风除去
    
    # 代破能力
    has_substitute = any(
        e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE
        for e in card.effects
    )
    if has_substitute:
        vul_bonus += 0.8  # 代破 = 双倍生存
    
    return vul_bonus


def trap_monster_dual_type_icp(card: Card, deck: list[Card]) -> float:
    """
    陷阱怪兽双重卡片类型ICP修正 (P45-GAP-TRAPMON):
    - 既是陷阱卡也是怪兽卡
    - 免疫针对怪兽/陷阱的单类型去除
    """
    if not card.is_trap_monster:
        return 0.0
    
    bonus = 0.0
    
    # 双类型免疫
    # 不会被"选场上1只效果怪兽"类效果选取（陷阱状态下不算怪兽）
    # 但会被"选场上1张魔法·陷阱卡"类效果选取
    # 净效果：略正向（对手需要更泛用的去除）
    bonus += 0.4
    
    # 陷阱态ATK/DEF
    if card.atk and card.atk >= 2000:
        bonus += 0.3
    
    return bonus

# P45-GAP-TOON: Toon怪兽ISD/OBB机制（GAP-15修复）
def toon_isd_multiplier(card: Card, deck: list[Card]) -> float:
    """
    Toon怪兽ISD乘数。
    spec §4.1.2: toon_dependency_discount = 0.85（需卡通世界在场才安全）
    返回值 ∈ {0.85, 1.0}，非Toon卡返回1.0（无影响）。
    """
    if not card.is_toon:
        return 1.0
    # 卡通世界被破坏时自身破坏 → 稳定性依赖 → ISD ×0.85
    return 0.85


def toon_isd_adjustment(card: Card, deck: list[Card]) -> float:
    """
    兼容旧接口：返回toon调整值（0.0），实际乘数由toon_isd_multiplier提供。
    保留供acc.py及外部调用，不再使用加法模式。
    """
    return 0.0


def toon_obb_bonus(card: Card, opponent_deck: list[Card]) -> float:
    """
    Toon怪兽OBB直接攻击溢价。
    spec §4.1.2: toon_direct_attack_bonus = 当对方无卡通怪兽时+0.5（直接攻击能力）
    """
    if not card.is_toon:
        return 0.0
    # 检查对手卡组中是否有卡通怪兽
    has_opponent_toon = any(
        c.is_toon for c in opponent_deck
    )
    if not has_opponent_toon:
        return 0.5  # 直接攻击对手玩家
    return 0.0

# P45-GAP-XYZCHANGE: 超量叠放替代ISD路径（GAP-12修复）

_XYZ_CHANGE_PATTERNS = [
    re.compile(r'(?:叠放|重叠).{0,10}(?:超量召唤|XYZ召唤)'),
    re.compile(r'以.{0,10}作为超量素材(?:来|进行)超量召唤'),
    re.compile(r'也能把.{0,30}叠放来超量召唤'),
]


def _has_xyz_change_path(card: Card) -> bool:
    """检测卡片是否具有叠放召唤替代路径（spec正则匹配）"""
    text = (card.effect_text or '') + (card.pendulum_effect or '')
    for pattern in _XYZ_CHANGE_PATTERNS:
        if pattern.search(text):
            return True
    # 也检查效果文本中是否包含Rank-Up魔法类模式
    if re.search(r'升阶魔法|RUM|Rank-Up|Rank[ -]?Up', text, re.IGNORECASE):
        return True
    return False


def apply_use_restriction_with_xyz_change_exemption(card: Card, deck: list[Card]) -> None:
    """
    P54-FIX-4: USE_RESTRICTION与XYZ_CHANGE_PATH交互澄清。
    根据OCG规则："在上面重叠来超量召唤"（stack summon）不经过标准超量召唤流程，
    因此"不能作为超量召唤的素材"的USE_RESTRICTION不适用。
    
    副作用：若卡片有叠放召唤替代路径 + 超量素材限制→添加豁免标记。
    """
    if not _has_xyz_change_path(card):
        return
    for effect in card.effects:
        if effect.trigger_condition == TriggerCondition.USE_RESTRICTION:
            if '超量素材' in effect.effect_text or 'XYZ素材' in effect.effect_text:
                # Stack summon bypasses material restriction
                # 豁免：在ISD计算中不因"不能作为超量素材"降低评分
                effect.isd_modifier = 'XYZ_CHANGE_EXEMPT'
    # 同时检查反向：如果C是"被叠放"的目标（底下的怪兽）
    for other in deck:
        if other.name == card.name:
            continue
        if _has_xyz_change_path(other):
            # other可以在card上叠放→card的USE_RESTRICTION同样豁免
            for effect in card.effects:
                if effect.trigger_condition == TriggerCondition.USE_RESTRICTION:
                    if '超量素材' in effect.effect_text or 'XYZ素材' in effect.effect_text:
                        effect.isd_modifier = 'BEING_STACKED_BY_XYZ_CHANGE'


def xyz_change_path_isd(card: Card, deck: list[Card]) -> float:
    """
    P45新增·超量叠放替代ISD路径（GAP-12修复）。
    spec §4.1.2: ISD_XYZ_CHANGE = 9.5（极高出性——不需要凑素材等级，
    仅需场上已有符合条件的超量怪兽）。
    调用方应使用 ISD_ED = max(ISD_ED, ISD_XYZ_CHANGE) 而非加法。
    """
    if not _has_xyz_change_path(card):
        return 0.0
    # 叠放召唤无需素材凑齐，出场门槛极低（≈ISD魔法卡级别）
    return 9.5


def xyz_change_path_bonus(card: Card, deck: list[Card]) -> float:
    """兼容旧接口：返回0.0，实际由xyz_change_path_isd + max()替代"""
    return 0.0

# P45-GAP-COUNTERATK: 指示物驱动动态ATK估算
def counter_atk_estimate(card: Card, deck: list[Card]) -> float:
    has_counter_atk = any(
        re.search(r'攻击力.*指示物', e.effect_text)
        for e in card.effects
    )
    if not has_counter_atk: return 0.0
    # 期望3个指示物 × 典型每指示物300ATK = 900额外ATK
    counter_support = sum(1 for c in deck if any(
        a.type == 'COUNTER_PLACE' for eff in c.effects for a in eff.atoms
    ))
    expected_counters = min(3 + counter_support * 0.5, 6)
    return expected_counters * 0.3  # 每指示物≈0.3 ATK归一化值

# §4.1.2: 超量叠放替代ISD路径
def xyz_overlay_alternative_isd(card: Card, deck: list[Card]) -> float:
    """超量怪兽可以通过叠放在同阶级怪兽上来出场（混沌超量等）"""
    if not (card.monster_type and card.monster_type.name == 'XYZ'): return 0.0
    bonus = 0.0
    for other in deck:
        if other.monster_type and other.monster_type.name == 'XYZ':
            if other.rank == card.rank:
                bonus += 0.6
            elif other.rank and card.rank and abs(other.rank - card.rank) == 1:
                bonus += 0.3  # 阶级差1的叠放（如升阶魔法）
    return min(bonus, 2.0)

# §6.3 P39-8: 墓地脆弱性全怪兽扩展
def grave_vulnerability_bonus(card: Card, deck: list[Card]) -> float:
    """P39-8 通用墓地脆弱性（全怪兽覆盖）
    评估C在墓地中暴露于对手干扰手段的脆弱性。
    返回值是ISD惩罚（负数），脆弱性越高惩罚越大。

    对手可通过以下泛用手段干扰墓地中的任何怪兽：
    1. 墓地除外系（D.D.乌鸦、墓穴的指名者等）→ 将C从墓地除外
    2. 墓地效果无效系（墓穴的指名者、技能抽取等适用墓地的无效类）→ 无效墓地效果
    3. 墓地封锁系（王家之谷等）→ 禁止墓地卡的效果发动/特殊召唤
    """
    if card.card_type.name != 'MONSTER':
        return 0.0

    # 1. 检查C在墓地中是否有保护效果
    has_gy_protection = False
    for eff in card.effects:
        # 检查原子级保护（DESTROY_SUBSTITUTE在墓地适用等）
        for a in eff.atoms:
            if a.type == 'DESTROY_SUBSTITUTE':
                source_locs = a.source_locations or set()
                if 'GY' in source_locs or 'HAND_GY' in source_locs:
                    has_gy_protection = True
                    break
            if a.type in ('BANISH_IMMUNE', 'IMMUNE_ACTIVATED_EFFECTS'):
                # 墓地中也能适用的保护
                tc_name = eff.trigger_condition.name if hasattr(eff.trigger_condition, 'name') else str(eff.trigger_condition)
                if tc_name in ('PASSIVE', 'PASSIVE_SUBSTITUTE'):
                    has_gy_protection = True
                    break
        if has_gy_protection:
            break
        # 检查效果文本中的墓地保护关键词
        eff_text = (eff.effect_text or '') + (eff.condition_text or '')
        if any(kw in eff_text for kw in ['不会从墓地除外', '在墓地存在时不能被除外', '不会被除外']):
            has_gy_protection = True
            break

    if has_gy_protection:
        base_gy_vul = 0.5  # 有保护 → 低脆弱
    else:
        # 无保护 → 评估威胁暴露
        # 保守估计：对手有至少1张墓地干扰卡的概率
        from probability_tables import GENERIC_GY_THREAT_LEVELS
        P_any_gy_threat = 1.0
        for p in GENERIC_GY_THREAT_LEVELS.values():
            P_any_gy_threat *= (1.0 - p)
        P_any_gy_threat = 1.0 - P_any_gy_threat
        # P_any_gy_threat ≈ 0.69（约69%的对局中对手有墓地干扰手段）
        base_gy_vul = P_any_gy_threat * 2.0  # → ~1.38

    # 返回负值作为ISD惩罚（脆弱性越高，ISD越低）
    return -base_gy_vul


# §4.2 P39-7: demand_driven_accessibility
def find_synchro_combinations(card: Card, deck: list[Card]) -> float:
    """§2.4.1.5b: MATERIAL_ROLE_FLEX — 同调素材角色翻转供给修正
    若D中有怪兽具有MATERIAL_ROLE_FLEX原子（可当作非调整使用），
    则为同调怪兽提供等效非调整素材供给，降低出场难度。
    """
    if not (card.monster_type and card.monster_type.name == 'SYNCHRO'):
        return 0.0
    # 查找D中具有MATERIAL_ROLE_FLEX的怪兽
    flex_providers = [
        other for other in deck
        if other.name != card.name
        for eff in other.effects
        for a in eff.atoms
        if a.type == 'MATERIAL_ROLE_FLEX'
    ]
    if not flex_providers:
        return 0.0
    # 每个提供者提供约0.3~0.5的等效非调整供给价值，上限1.2
    return min(len(flex_providers) * 0.4, 1.2)


def _cost_scope_matches_card(scope_type: str, scope_value: str, card: Card) -> bool:
    """检查cost的scope条件是否匹配卡C（用于DDA cost需求计算）。
    spec例: 凡人的施舍（要求通常怪兽作为cost）→ 钢铁巨神像(通常怪兽)匹配。
    """
    if scope_type == 'EXACT_NAME':
        return scope_value == card.name
    if scope_type == 'ARCHETYPE':
        return card.archetypes and scope_value in card.archetypes
    if scope_type == 'RACE':
        return card.race == scope_value
    if scope_type == 'ATTRIBUTE':
        return card.attribute == scope_value
    if scope_type == 'LEVEL_EXACT':
        return str(card.level or 0) == scope_value
    if scope_type == 'CARD_TYPE':
        if scope_value == 'MONSTER':
            return card.card_type.name == 'MONSTER'
        return card.card_type.name == scope_value
    if scope_type in ('MONSTER_CARD_TYPE', 'MONSTER_CARD_TYPE_SINGLE'):
        MONSTER_MAP = {
            '通常怪兽': 'NORMAL', '效果怪兽': 'EFFECT',
            '融合怪兽': 'FUSION', '同调怪兽': 'SYNCHRO',
            '超量怪兽': 'XYZ', '链接怪兽': 'LINK',
            '连接怪兽': 'LINK', '仪式怪兽': 'RITUAL',
            '灵摆怪兽': 'PENDULUM',
        }
        enum_val = MONSTER_MAP.get(scope_value, scope_value.upper())
        return card.monster_type is not None and card.monster_type.name == enum_val
    if scope_type == 'ANY_MONSTER':
        return card.card_type.name == 'MONSTER'
    if scope_type == 'ANY_CARD':
        return True
    # 其他scope类型：保守视为不匹配（仅泛用cost）
    return False


def demand_driven_accessibility_bonus(card: Card, deck: list[Card]) -> float:
    """ACC需求驱动可达性: D中卡是否需要C?

    涵盖三种需求来源:
    1. 原子作用域需求（ARCHETYPE / RACE / LEVEL_EXACT / EXACT_NAME）
    2. 素材需求（其他额外卡组怪兽的召唤素材约束中需要C的种族/属性/字段等）
    3. Cost需求（其他卡的cost需要C作为cost载体——如凡人的施舍的丢弃cost）
    """
    bonus = 0.0
    for other in deck:
        if other.name == card.name:
            continue
        # --- 素材需求（检查其他卡的 MaterialRequirement） ---
        mat = getattr(other, 'material_requirement', None)
        if mat is not None:
            # 指名素材需求
            if hasattr(mat, 'named_material') and mat.named_material == card.name:
                bonus += 0.25
            if hasattr(mat, 'named_materials') and card.name in mat.named_materials:
                bonus += 0.25
            # 种族素材需求（spec例: 需要机械族素材的怪兽）
            if hasattr(mat, 'race_restriction') and mat.race_restriction and mat.race_restriction == card.race:
                bonus += 0.2
            # 属性素材需求
            if hasattr(mat, 'attribute_restriction') and mat.attribute_restriction and mat.attribute_restriction == card.attribute:
                bonus += 0.15
            # 字段素材需求
            if hasattr(mat, 'archetype_restriction') and mat.archetype_restriction:
                if card.archetypes and mat.archetype_restriction in card.archetypes:
                    bonus += 0.2

        for e in other.effects:
            # --- 原子作用域需求 ---
            for a in e.atoms:
                for sg in (a.scopes_groups or []):
                    for s in sg:
                        st = s.scope_type if hasattr(s, 'scope_type') else ''
                        sv = s.value if hasattr(s, 'value') else ''
                        if st == 'ARCHETYPE' and sv in card.archetypes:
                            bonus += 0.2
                        if st == 'RACE' and sv == card.race:
                            bonus += 0.1
                        if st == 'LEVEL_EXACT' and sv == str(card.level or 0):
                            bonus += 0.1
                        if st == 'EXACT_NAME' and sv == card.name:
                            bonus += 0.3  # 精确指名需求
            # --- Cost需求 ---
            for cost in e.costs:
                # 泛用cost（丢弃、解放、送墓等）——任何卡都可以作为cost载体
                if cost.type in (
                    'COST_DISCARD',
                    'COST_TRIBUTE',
                    'COST_SEND_TO_GY',
                    'COST_SEND_SELF_TO_GY_FROM_HAND',
                ):
                    # spec例: 凡人的施舍→DDA += 0.8（高需求cost卡）
                    # 需要检查cost scope中是否有具体的卡匹配条件，非泛型cost才有高需求值
                    has_specific_match = False
                    # 检查cost.scope是否匹配C
                    if cost.scope and hasattr(cost.scope, 'scope_type') and hasattr(cost.scope, 'value'):
                        sc_st = cost.scope.scope_type
                        sc_sv = cost.scope.value
                        if _cost_scope_matches_card(sc_st, sc_sv, card):
                            bonus += 0.8
                            has_specific_match = True
                    # 检查cost.scope_constraints中是否有匹配C的
                    if not has_specific_match:
                        for sc in getattr(cost, 'scope_constraints', []):
                            if hasattr(sc, 'scope_type') and hasattr(sc, 'value'):
                                sc_st = sc.scope_type
                                sc_sv = sc.value
                                if _cost_scope_matches_card(sc_st, sc_sv, card):
                                    bonus += 0.8
                                    has_specific_match = True
                                    break
                    if not has_specific_match:
                        bonus += 0.1  # 泛用cost载体（无特定scope约束）
                # 精确指名cost
                if cost.scope and hasattr(cost.scope, 'scope_type') and cost.scope.scope_type == 'EXACT_NAME':
                    if cost.scope.value == card.name:
                        bonus += 0.3
                # cost scope_constraints 中的EXACT_NAME
                for sc in getattr(cost, 'scope_constraints', []):
                    if hasattr(sc, 'scope_type') and sc.scope_type == 'EXACT_NAME' and sc.value == card.name:
                        bonus += 0.3
    return min(bonus, 2.0)


def banished_multi_step_isd(card: Card, deck: list[Card]) -> float:
    """PXX/P25-ISSUE-3: 多步出场路径 ISD — 被除外→自身特召

    部分怪兽不通过直接祭品召唤出场，而是依赖
    "触发事件→自身特召"的多步路径。例如：卡从手卡·墓地除外时（代破代价或被对手除外）→
    触发 ON_BANISHED_FROM_HAND_GY → SS_SELF_FROM_BANISH 自身特召。

    spec §4.1.1 P25新增·ISSUE-3修复:
    返回多步路径独立ISD值（而非相对于7.0的增量），
    由调用方与祭品路径ISD取max。
    """
    max_banished_isd = 0.0
    for eff in card.effects:
        tc = eff.trigger_condition
        if tc in (
            TriggerCondition.ON_BANISHED,
            TriggerCondition.ON_BANISHED_FROM_HAND,
            TriggerCondition.ON_BANISHED_FROM_GY,
            TriggerCondition.ON_BANISHED_FROM_HAND_GY,
            TriggerCondition.ON_BANISHED_FROM_FIELD,
        ):
            has_ss_self_from_banish = any(a.type == 'SS_SELF_FROM_BANISH' for a in eff.atoms)
            if has_ss_self_from_banish:
                from probability_tables import TIMING_WINDOW
                tc_str = tc.name if hasattr(tc, 'name') else str(tc)
                P_banish = TIMING_WINDOW.get(tc_str, 0.30)
                # §4.1.1: banished_isd = 7.0 × P_banish（基础分7.0，条件触发，不需通召/祭品）
                banished_isd = 7.0 * P_banish
                # 若C有效果可将自身除外（如代破代价），P_banish额外提升
                # §4.1.1: if C has DESTROY_SUBSTITUTE_BANISH_SELF atom → banished_isd = min(10.0, banished_isd × 1.5)
                has_destroy_sub_banish_self = any(
                    a.type == 'DESTROY_SUBSTITUTE_BANISH_SELF'
                    for eff2 in card.effects for a in eff2.atoms
                )
                has_self_banish_cost = any(
                    c.type in ('COST_BANISH_SELF', 'COST_BANISH_SELF_FROM_FIELD', 'COST_BANISH_SELF_FROM_GY')
                    for eff2 in card.effects for c in eff2.costs
                )
                if has_destroy_sub_banish_self or has_self_banish_cost:
                    banished_isd = min(10.0, banished_isd * 1.5)
                max_banished_isd = max(max_banished_isd, banished_isd)
    return max_banished_isd


def summon_rule_cost_feasibility(card: Card, deck: list[Card] | None = None) -> float:
    """P53-ARCH-6/P53-ARCH-9: 召唤规则成本可行性
    基于 COST_TRIBUTE_THRESHOLD 的 N_expected 使用离散层级估算
    满足阈值型解放条件的难度。
    返回值 ∈ (0, 1]，值越大表示成本越容易满足。
    用于 ISD（整合战略深度）评分中的召唤规则成本修正。

    对应 spec §4.1.1 line 8295-8301:
    - N_expected ≤ 2 → feasibility=0.90
    - N_expected ≤ 4 → feasibility=0.55
    - N_expected > 4 → feasibility=0.25
    - COST_BANISH_FROM_DECK_NAMED等→ feasibility基于D中目标卡密度
    - 文本型（无具体数值）→ feasibility=0.50
    """
    worst = 1.0
    for eff in card.effects:
        for cost in eff.costs:
            if cost.type == "COST_TRIBUTE_THRESHOLD" and cost.threshold_converge is not None:
                tc = cost.threshold_converge
                n_exp = max(tc.N_expected, 1)
                # spec §4.1.1: 离散层级替代连续公式
                if n_exp <= 2:
                    feasibility = 0.90
                elif n_exp <= 4:
                    feasibility = 0.55
                else:
                    feasibility = 0.25
                worst = min(worst, max(feasibility, 0.01))
            elif cost.type == "COST_BANISH_FROM_DECK_NAMED":
                # P50-FIX-10: feasibility基于D中目标卡密度
                if deck is not None and cost.scope and cost.scope.scope_type == "EXACT_NAME":
                    target_name = cost.scope.value
                    count_in_D = sum(1 for c in deck if c.name == target_name)
                    # 密度映射：0→0.0, 1→0.33, 2→0.67, 3+→1.0
                    density_feasibility = {0: 0.0, 1: 0.33, 2: 0.67}.get(min(count_in_D, 3), 1.0)
                    feasibility = max(density_feasibility, 0.01)
                else:
                    # 无D信息时使用默认保守估计
                    feasibility = 0.50
                worst = min(worst, feasibility)
    # 若无任何匹配cost类型 → 返回默认保守估计0.50
    if worst == 1.0:
        return 0.50
    return worst


def named_card_requirement_isd_penalty(card: Card, deck: list[Card]) -> float:
    """P50-FIX-10: SUMMON_RULE指定卡名费用对ISD的惩罚

    当SUMMON_RULE的出场条件涉及将特定卡名的卡除外/送墓/解放时
    （如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"），
    ISD受限于D中是否存在目标卡。此约束是卡组建设层面的硬约束
    ——若D中不投入目标卡，C完全无法出场。

    返回值 ∈ [-10.0, 0.0]，负值表示对ISD的惩罚（加性修正）。
    非SUMMON_RULE或无指名卡依赖时返回0.0。

    spec §4.1.1 (P50-FIX-10):
    - target_count == 0 → -10.0 (ISD归零)
    - target_count == 1 → -2.0 (+回收减免)
    - target_count == 2 → -0.5
    - target_count >= 3 →  0.0
    """
    # 仅对SUMMON_RULE怪兽生效
    has_summon_rule = any(
        eff.trigger_condition == TriggerCondition.SUMMON_RULE
        for eff in card.effects
    )
    if not has_summon_rule:
        return 0.0

    # 从SUMMON_RULE效果的cost中提取指定卡名
    named_cards_from_summon_rule: set[str] = set()

    for eff in card.effects:
        if eff.trigger_condition != TriggerCondition.SUMMON_RULE:
            continue
        # 从cost scope中提取EXACT_NAME
        for cost in eff.costs:
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_cards_from_summon_rule.add(cost.scope.value)
            # 也检查scope_constraints中的EXACT_NAME
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_cards_from_summon_rule.add(sc.value)
        # 从eff.cost_text中用「」提取精确卡名
        if eff.cost_text:
            from scoring.icp import extract_exact_names
            for name in extract_exact_names(eff.cost_text):
                named_cards_from_summon_rule.add(name)
        # 也从card.named_references中提取（覆盖cost_text未能捕获的场景）
        for ref in card.named_references:
            named_cards_from_summon_rule.add(ref)

    if not named_cards_from_summon_rule:
        return 0.0

    # 计算最严重的惩罚（取所有指名卡的最小ISD修正）
    worst_penalty = 0.0

    for target_name in named_cards_from_summon_rule:
        if target_name == card.name:
            continue  # 跳过自身引用

        target_count = sum(1 for c in deck if c.name == target_name)

        if target_count == 0:
            penalty = -10.0
        elif target_count == 1:
            penalty = -2.0
            # 额外：若目标卡被除外后自身有效果可回收→折扣减轻
            target_card = next((c for c in deck if c.name == target_name), None)
            if target_card:
                has_recovery = any(
                    a.type in ("RECOVER_FROM_BANISH", "SS_FROM_BANISH",
                               "RECOVER_FROM_EXCLUDED", "SS_SELF_FROM_BANISH")
                    for eff_tc in target_card.effects
                    for a in eff_tc.atoms
                )
                if has_recovery:
                    penalty += 1.0  # 部分减免
        elif target_count == 2:
            penalty = -0.5
        else:  # >= 3
            penalty = 0.0

        worst_penalty = min(worst_penalty, penalty)

    return worst_penalty


def summon_rule_cost_ease(card: Card, deck: list[Card]) -> float:
    """P53-FIX-4: SUMMON_RULE的tribute_ease修正
    
    对于SUMMON_RULE涉及场上怪兽解放的场景，D中提供祭品支援的卡
    同样可以降低实际出场难度。
    
    返回值 ∈ [0, 1)，值越大表示支援越充分。
    effective_feasibility = summon_rule_cost_feasibility × (1 + summon_rule_cost_ease × 0.3)
    """
    import re as _re
    
    # D中能增加通召权的卡数
    extra_normal_count = 0
    # D中"可以作为N只解放"的卡数
    tribute_substitute_count = 0
    # D中能产生衍生物的卡数
    token_produce_count = 0
    # D中ATK≥2500怪兽数
    high_atk_count = 0
    # D中怪兽总数
    total_monsters = sum(1 for m in deck if m.card_type == CardType.MONSTER)
    
    for other in deck:
        effect_text = (getattr(other, 'desc', '') or other.effect_text or '')
        
        # 检测增加通召权
        if _re.search(r'(?:通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(?:手续|条件)不需要)', effect_text):
            extra_normal_count += 1
        
        # 检测代替祭品
        if _re.search(r'(?:可以作为\d只解放的代替|当作\d只(?:的)?解放|可以(?:把|将).*作为解放的代替|不需要解放|可以作为\d只的数量解放|可以作为\d只的(?:数量)?(?:解放|祭品))', effect_text):
            # 检查是否已通过原子提取为TRIBUTE_SUBSTITUTE_DOUBLE
            has_sub_atom = any(
                a.type == 'TRIBUTE_SUBSTITUTE_DOUBLE'
                for eff in other.effects for a in eff.atoms
            )
            if not has_sub_atom:
                # 未提取但文本匹配，仍计入
                pass
            tribute_substitute_count += 1
        
        # 检测衍生物产量
        if _re.search(r'(?:衍生物|token|Token|TOKEN)', effect_text):
            # 检查是否有SS_TOKEN原子
            has_token_atom = any(
                a.type == 'SS_TOKEN'
                for eff in other.effects for a in eff.atoms
            )
            if has_token_atom:
                token_produce_count += 1
        
        # 高ATK怪兽
        if hasattr(other, 'atk') and other.atk is not None and other.atk >= 2500:
            high_atk_count += 1
    
    # P53-FIX-4 公式
    ease = min(1.0,
        0.15  # 基础值（比通常召唤tribute_ease的0.20更低）
        + 0.25 * (extra_normal_count / 40.0)
        + 0.45 * (tribute_substitute_count / 40.0)
        + 0.55 * (token_produce_count / 2.0)  # 平均每回合衍生物产量≈count/1
        + 0.20 * (high_atk_count / max(5, total_monsters))
    )
    return ease


def poisson_cdf(k: int, lambda_: float) -> float:
    """
    泊松分布CDF：P(X ≤ k)
    spec P51新增·ARCH-4·ISD条件性出场成本因子
    """
    import math
    cdf = 0.0
    for i in range(k + 1):
        cdf += (lambda_ ** i) * math.exp(-lambda_) / math.factorial(i)
    return min(cdf, 1.0)


def calculate_conditional_ISD(card: Card, deck: list[Card]) -> float:
    """
    P51-ARCH-4: 计算包含自身祭品减免效果的怪兽的条件性ISD路径值。
    返回条件性出场路径的ISD（不含tribute_ease，由调用方与标准ISD取max）。
    与tribute_ease（D中他者提供的支援）正交。

    spec §4.1.1 P51新增·ARCH-4·ISD条件性出场成本因子:
    当卡片自身的效果文本声明"在条件X下可以不用解放作召唤"时
    （即包含CONDITIONAL_NORMAL_SUMMON_MODIFICATION触发条件），
    引入条件概率路径：ISD_conditional = conditional_isd_value × P(condition_met | D)。
    """
    # 标准ISD（纯静态等级→基础分）
    level = card.level or 0
    if 5 <= level <= 6:
        base_isd = 7.0
    elif level >= 7:
        base_isd = 4.0
    else:
        base_isd = 10.0  # Lv1-4无需祭品，不受影响

    # 检测是否有条件性祭品减免
    has_conditional_bypass = False
    conditional_isd_value = base_isd
    p_condition_met = 0.0

    for effect in card.effects:
        if effect.trigger_condition == TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            has_conditional_bypass = True

            # 提取减免后的等效ISD（免祭品→等同Lv4的10.0）
            # 对于双祭品减免（Lv7+）→等效ISD=7.0（仅需1祭品，而非2只）
            if level >= 7:
                effect_text = effect.effect_text or ''
                if '不用解放' in effect_text:
                    idx = effect_text.index('不用解放')
                    if '解放' not in effect_text[idx + 4:]:
                        conditional_isd_value = 10.0  # 完全免祭品
                    else:
                        conditional_isd_value = 7.0   # 减免1只，仍需1只
                else:
                    conditional_isd_value = 7.0
            elif 5 <= level <= 6:
                conditional_isd_value = 10.0  # 原本1祭品→免祭品
            else:
                conditional_isd_value = base_isd  # Lv1-4无需祭品，不受影响

            # === 条件满足概率 P(condition_met | D) ===
            condition_text = effect.condition_text or ''

            # 模式1：场上有N张以上字段卡（如"自己场上有「娱乐伙伴」卡2张以上存在"）
            if '场上有' in condition_text and '以上' in condition_text:
                import re as _re
                # 提取字段名（位于「」内）
                archetype_match = _re.search(r'「([^」]+)」', condition_text)
                threshold_match = _re.search(r'(\d+)张以上', condition_text)
                archetype = archetype_match.group(1) if archetype_match else ''
                threshold = int(threshold_match.group(1)) if threshold_match else 2

                # P(条件满足) = P(D中该字段卡铺开≥threshold张)
                field_card_count = sum(
                    1 for other in deck
                    if archetype and archetype in other.archetypes
                )
                # 简化估算：假设D中每3张该字段卡≈能铺开1张在场
                expected_on_field = field_card_count / 3.0
                # 用泊松分布近似估算 P(X ≥ threshold) = 1 - P(X ≤ threshold - 1)
                p_condition_met = 1.0 - poisson_cdf(threshold - 1, expected_on_field)
                # 范围限制
                p_condition_met = max(0.05, min(0.95, p_condition_met))

            # 模式2：通用条件（如"对方场上有怪兽存在"）
            elif '对方场上有' in condition_text:
                p_condition_met = 0.85
            elif '自己场上没有怪兽' in condition_text:
                p_condition_met = 0.60
            else:
                # 通用估计
                p_condition_met = 0.50

            break  # 只处理第一个CONDITIONAL_NORMAL_SUMMON_MODIFICATION效果

    if has_conditional_bypass:
        # === 条件性ISD公式 ===
        # ISD_conditional = conditional_isd_value × P(condition_met)
        isd_conditional = conditional_isd_value * p_condition_met
        return max(base_isd, isd_conditional)
    else:
        # 无条件减免路径→返回0（由调用方使用标准ISD）
        return 0.0


def _count_event_producers_in_D(card: Card, deck: list[Card], event_tc: TriggerCondition) -> int:
    """统计 D 中能制造指定事件的卡数量（用于动态 P(event_occurs) 修正）。

    根据触发事件类型映射到对应生产行为的原子类型，扫描D中所有卡
    的有效果包含该生产行为。
    """
    # 触发事件 → 生产行为原子类型 映射
    EVENT_TO_PRODUCER_ATOMS = {
        TriggerCondition.ON_SYNCHRO_SUMMON: {"SYNCHRO_SUMMON"},
        TriggerCondition.ON_FUSION_SUMMON: {"FUSION_SUMMON"},
        TriggerCondition.ON_XYZ_SUMMON: {"XYZ_SUMMON"},
        TriggerCondition.ON_LINK_SUMMON: {"LINK_SUMMON"},
        TriggerCondition.ON_RITUAL_SUMMON: {"SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_HAND_NO_SPELL", "SS_RITUAL_FROM_DECK"},
        TriggerCondition.ON_PENDULUM_SUMMON: set(),  # 灵摆召唤无直接原子类型
        TriggerCondition.ON_NORMAL_SUMMON: set(),   # 无不需原子检测
        TriggerCondition.ON_SPECIAL_SUMMON: {"SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_BANISH", "SS_FROM_HAND",
                                              "SS_FROM_EXTRA_DECK", "SS_UNSPECIFIED", "SS_SELF_FROM_HAND",
                                              "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH",
                                              "SS_SELF_FROM_PENDULUM_ZONE", "SS_TOKEN",
                                              "FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON",
                                              "SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_HAND_NO_SPELL", "SS_RITUAL_FROM_DECK"},
        TriggerCondition.ON_SUMMON: {"FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON",
                                     "SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_HAND", "SS_FROM_EXTRA_DECK",
                                     "SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_HAND_NO_SPELL", "SS_RITUAL_FROM_DECK",
                                     "SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY"},
        TriggerCondition.ON_DESTROYED: {"DESTROY", "DESTROY_MASS", "DESTROY_MULTI"},
        TriggerCondition.ON_SENT_TO_GY: {"SEND_TO_GY", "MILL_DECK_EXACT", "MILL_DECK_RANGE", "MILL_DECK_TOP",
                                          "MILL_HAND", "DESTROY", "DESTROY_MASS", "DESTROY_MULTI",
                                          "COST_TRIBUTE", "COST_TRIBUTE_SELF"},
        TriggerCondition.ON_BATTLE_DAMAGE: {"LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK", "LP_DAMAGE_EFFECT", "DIRECT_ATTACK", "MULTI_ATTACK"},
        TriggerCondition.ON_EFFECT_DAMAGE: {"LP_DAMAGE", "LP_DAMAGE_EFFECT", "LP_DAMAGE_SCALED"},
        TriggerCondition.ON_ATTACK_DECLARED: {"DIRECT_ATTACK", "MULTI_ATTACK", "EXTRA_ATTACK"},
        TriggerCondition.ON_BANISHED: {"BANISH", "BANISH_FACEDOWN", "COST_BANISH"},
        # P60-TI-ALIGN: ON_ADDED_TO_HAND——检索/加入手卡触发事件
        TriggerCondition.ON_ADDED_TO_HAND: {"SEARCH_EXACT_NAME", "SEARCH_ARCHETYPE", "SEARCH_RACE",
                                            "SEARCH_ATTRIBUTE", "SEARCH_LEVEL", "SEARCH_ATK_DEF",
                                            "SEARCH_ANY_MONSTER", "SEARCH_BY_MONSTER_CARD_TYPE",
                                            "SEARCH_ANY_CARD", "SEARCH_MULTI", "SELECT_ADD_TO_HAND"},
    }

    producer_atoms = EVENT_TO_PRODUCER_ATOMS.get(event_tc, set())
    if not producer_atoms:
        # 对于无对应原子类型的触发事件（ON_NORMAL_SUMMON等），
        # 回退：检查D中是否有卡的效果文本包含相关关键词
        event_keywords = {
            TriggerCondition.ON_NORMAL_SUMMON: "通常召唤",
            TriggerCondition.ON_PENDULUM_SUMMON: "灵摆召唤",
        }
        keyword = event_keywords.get(event_tc, "")
        if keyword:
            return sum(1 for other in deck if other.name != card.name and keyword in (other.effect_text or ""))
        return 0

    count = 0
    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for a in eff.atoms:
                if a.type in producer_atoms:
                    count += 1
                    break  # 每张卡只计1次
            else:
                continue
            break
    return count


_P_EVENT_MAP_SPEC: dict[TriggerCondition, float] = {
    # 召唤事件（spec §4.1.1 P(event_occurs) 量化表）
    TriggerCondition.ON_SYNCHRO_SUMMON: 0.40,   # 同调召唤成功
    TriggerCondition.ON_FUSION_SUMMON: 0.35,    # 融合召唤成功
    TriggerCondition.ON_XYZ_SUMMON: 0.45,       # 超量召唤成功
    TriggerCondition.ON_LINK_SUMMON: 0.55,      # 链接召唤成功
    TriggerCondition.ON_RITUAL_SUMMON: 0.25,    # 仪式召唤成功
    TriggerCondition.ON_PENDULUM_SUMMON: 0.30,  # 灵摆召唤成功
    TriggerCondition.ON_NORMAL_SUMMON: 0.90,    # 通常召唤成功
    TriggerCondition.ON_SPECIAL_SUMMON: 0.85,   # 特殊召唤成功（泛用）
    TriggerCondition.ON_SUMMON: 0.90,           # 召唤成功（泛用，取较低值）
    # 游戏事件
    TriggerCondition.ON_DESTROYED: 0.70,        # 怪兽被破坏
    TriggerCondition.ON_SENT_TO_GY: 0.80,       # 卡被送去墓地
    TriggerCondition.ON_BATTLE_DAMAGE: 0.60,    # 战斗伤害
    TriggerCondition.ON_EFFECT_DAMAGE: 0.55,    # 效果伤害
    TriggerCondition.ON_ATTACK_DECLARED: 0.85,  # 攻击宣言
    TriggerCondition.ON_BANISHED: 0.30,         # 卡被除外
    # P60-TI-ALIGN: ON_ADDED_TO_HAND——检索/加入手卡
    TriggerCondition.ON_ADDED_TO_HAND: 0.50,    # 检索行为期望每局约50%概率产生
}


def event_driven_isd(card: Card, deck: list[Card]) -> float:
    """P17修复·事件触发型特殊召唤 ISD 模型（Event-Driven ISD）

    spec §4.1.1: 对于出场方式依赖游戏事件（而非玩家主动发动或静态场上条件）
    的怪兽，使用独立的 event_driven_ISD 公式。

    ISD_event = base_availability × P(event_occurs) × P(card_survives_until_event) × 10

    包含 spec §4.1.1 P(event_occurs) 量化表 及 动态 P(event_occurs) 修正。

    返回值 ∈ [0.0, 10.0]（非事件触发型返回 0.0，由调用方使用标准ISD）。
    """
    # 仅对怪兽卡适用
    if card.card_type != CardType.MONSTER:
        return 0.0

    # ===== 检测事件触发型路径 =====
    # 检测该卡是否有SS_SELF类型原子且为事件触发型（非IGNITION）
    is_event_driven = False
    event_type: TriggerCondition | None = None

    # 所有可触发SS_SELF的事件触发条件集合
    event_trigger_conditions = {
        TriggerCondition.ON_BATTLE_DAMAGE,
        TriggerCondition.ON_EFFECT_DAMAGE,
        TriggerCondition.ON_ATTACK_DECLARED,
        TriggerCondition.ON_DESTROYED,
        TriggerCondition.ON_SENT_TO_GY,
        TriggerCondition.ON_BANISHED,
        TriggerCondition.ON_SUMMON,
        TriggerCondition.ON_SPECIAL_SUMMON,
        TriggerCondition.ON_NORMAL_SUMMON,
        TriggerCondition.ON_SYNCHRO_SUMMON,
        TriggerCondition.ON_FUSION_SUMMON,
        TriggerCondition.ON_XYZ_SUMMON,
        TriggerCondition.ON_LINK_SUMMON,
        TriggerCondition.ON_RITUAL_SUMMON,
        TriggerCondition.ON_PENDULUM_SUMMON,
    }

    for eff in card.effects:
        if eff.trigger_condition in event_trigger_conditions:
            # 检查是否包含SS_SELF类型的原子
            for a in eff.atoms:
                if a.type in (
                    "SS_SELF_FROM_HAND", "SS_SELF_FROM_GY",
                    "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH",
                ):
                    is_event_driven = True
                    event_type = eff.trigger_condition
                    break
            if is_event_driven:
                break

    if not is_event_driven:
        return 0.0

    # ===== base_availability：卡在手卡的天然可用性 =====
    # spec §4.1.1: 基线为 1.0（该卡在卡组中即有天然可用性）
    # 起手5张中至少有1张此卡的概率 ≈ 5/40 = 0.125（参考信息，非直接计算公式）
    base_availability = 1.0
    # 检索加成
    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for a in eff.atoms:
                if a.type and a.type.startswith("SEARCH"):
                    base_availability += 0.3
                    break
            # 字段检索（SEARCH + scope含字段匹配）
            for a in eff.atoms:
                if a.type and a.type.startswith("SEARCH") and a.scopes_groups:
                    for sg in a.scopes_groups:
                        for sc in sg:
                            if sc.scope_type in ("EXACT_ARCHETYPE", "ARCHETYPE"):
                                base_availability += 0.2
                                break
    base_availability = min(base_availability, 2.0)

    # ===== P(event_occurs)：触发事件在一局游戏中发生的概率 =====
    # 使用 spec §4.1.1 P(event_occurs) 量化表
    p_event = _P_EVENT_MAP_SPEC.get(event_type, 0.50)

    # 动态 P(event_occurs) 修正（基于 D 扫描）
    n_event_producers = _count_event_producers_in_D(card, deck, event_type)
    if n_event_producers >= 3:
        p_event = min(1.0, p_event + 0.15)
    elif n_event_producers == 0:
        p_event *= 0.3  # 该事件在此卡组中极不可能发生
    # 若 C 自身能制造该事件
    self_produces_event = any(
        a.type in {"SYNCHRO_SUMMON", "FUSION_SUMMON", "XYZ_SUMMON", "LINK_SUMMON"}
        for eff in card.effects
        for a in eff.atoms
    )
    if self_produces_event:
        p_event += 0.1

    # ===== P(card_survives_until_event)：手卡存活到事件发生 =====
    p_survive = 0.85
    # 对手有手牌破坏手段？粗略检查D中是否有相关卡
    has_hand_destruction = any(
        "丢弃" in (getattr(c, 'desc', '') or c.effect_text or '') or "手札" in (getattr(c, 'desc', '') or c.effect_text or '')
        for c in deck if c.name != card.name
    )
    if has_hand_destruction:
        p_survive *= 0.7

    # ===== 计算最终 ISD_event =====
    isd_event = base_availability * p_event * p_survive * 10.0
    isd_event = max(1.0, min(10.0, isd_event))

    return isd_event


def _card_has_protection_from(C: Card, protection_type: str) -> bool:
    """检查C是否具有指定的保护/免疫效果。
    protection_type: 'BATTLE_DESTROY' | 'EFFECT_DESTROY'
    """
    target_types = {
        'BATTLE_DESTROY': {'BATTLE_DESTROY_IMMUNE', 'BATTLE_DESTROY_IMMUNE_AURA'},
        'EFFECT_DESTROY': {'EFFECT_DESTROY_IMMUNE', 'EFFECT_DESTROY_IMMUNE_AURA', 'UNAFFECTED_BY_EFFECTS'},
    }
    atom_names = target_types.get(protection_type, set())
    if not atom_names:
        return False
    for eff in C.effects:
        for a in eff.atoms:
            if a.type in atom_names:
                return True
    return False


def _count_cards_that_can_send_to_gy(C: Card, deck: list[Card]) -> int:
    """统计 D 中能将 C（或C所属类型）送墓/破坏的卡数量。
    用于 gy_path_reachability 评分中的 D 支援加分。
    """
    # D 中拥有以下破坏/送墓相关原子类型的卡
    send_atom_types = {"DESTROY", "DESTROY_MASS", "DESTROY_MULTI", "SEND_TO_GY",
                       "TRIBUTE", "COST_TRIBUTE", "COST_DESTROY_SELF", "COST_TRIBUTE_SELF"}
    count = 0
    for other in deck:
        if other.name == C.name:
            continue
        for eff in other.effects:
            found = False
            for a in eff.atoms:
                if a.type in send_atom_types:
                    # 检查范围是否涵盖C
                    if not a.scopes_groups:
                        count += 1
                        found = True
                        break
                    # 有scope约束，粗略检查是否可能涵盖C
                    for sg in a.scopes_groups:
                        for sc in sg:
                            if sc.scope_type in ("ANY_MONSTER", "ANY_CARD", "SELF_ONLY"):
                                count += 1
                                found = True
                                break
                            if sc.scope_type == "ARCHETYPE" and sc.value in C.archetypes:
                                count += 1
                                found = True
                                break
                        if found:
                            break
                if found:
                    break
    return count


def calculate_gy_path_reachability(card: Card, deck: list[Card]) -> float:
    """P49-FIX-3: 计算从场上到GY/BANISH区域的路径可达性。

    对于效果发源地是GY/BANISH的卡，不仅有'上场'需求，还有'上场后进目标区域'的第二段路径。
    gy_path_reachability 量化该第二段路径的可行性，取值 [0.30, 1.00]。

    评分体系（累加后归一化到0.30~1.00）：
    - 基础保底分：+5.0
    - 自我送墓能力：+6.0
    - 可作链接素材：+5.0
    - 调整怪兽：+4.0
    - ATK < 1500：+2.5
    - ATK 1500~2000：+1.5
    - ATK 2000~2500：+0.5
    - D支援送墓卡（每张+1.0，上限+3.0）
    - 额外怪兽ATK≥2500：-1.5
    - 战斗破坏免疫：-4.0
    - 效果破坏免疫：-3.0

    归一化公式：gy_path_reachability = 0.30 + 0.70 × min(1.0, max(0.0, raw / 12.0))
    """
    # --- 加分项 ---
    gy_path_raw = 5.0  # 基础分：场上怪兽终将被去除/作为素材

    # 自身有送墓/解放/破坏自身的效果
    has_self_send = False
    for eff in card.effects:
        for a in eff.atoms:
            if a.type in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI", "TRIBUTE", "SEND_TO_GY"):
                if a.target_owner in (TargetOwner.OWN, TargetOwner.SELF) or a.is_self:
                    has_self_send = True
                    break
        if has_self_send:
            break
        for c in eff.costs:
            if c.type in ("COST_DESTROY_SELF", "COST_TRIBUTE_SELF", "COST_SEND_SELF_TO_GY",
                          "COST_SEND_SELF_TO_GY_FROM_HAND"):
                has_self_send = True
                break
    if has_self_send:
        gy_path_raw += 6.0

    # 可作为链接素材（任何怪兽都可以作为链接素材使用）
    if card.monster_type is not None:
        gy_path_raw += 5.0

    # 调整怪兽
    if card.is_tuner:
        gy_path_raw += 4.0

    # ATK 阈值
    if card.atk is not None:
        if card.atk < 1500:
            gy_path_raw += 2.5
        elif card.atk < 2000:
            gy_path_raw += 1.5
        elif card.atk < 2500:
            gy_path_raw += 0.5

    # D中可送墓/破坏己方卡（每张+1.0，上限+3.0）
    d_support = _count_cards_that_can_send_to_gy(card, deck)
    gy_path_raw += min(3.0, d_support * 1.0)

    # --- 扣分项 ---

    # 额外怪兽ATK≥2500
    if card.monster_type in (MonsterType.FUSION, MonsterType.SYNCHRO,
                              MonsterType.XYZ, MonsterType.LINK):
        if card.atk is not None and card.atk >= 2500:
            gy_path_raw -= 1.5

    # 战斗破坏免疫
    if _card_has_protection_from(card, 'BATTLE_DESTROY'):
        gy_path_raw -= 4.0

    # 效果破坏免疫
    if _card_has_protection_from(card, 'EFFECT_DESTROY'):
        gy_path_raw -= 3.0

    # --- 归一化 ---
    gy_path_reachability = 0.30 + 0.70 * min(1.0, max(0.0, gy_path_raw / 12.0))
    gy_path_reachability = min(1.0, max(0.30, gy_path_reachability))

    return gy_path_reachability


def two_stage_gy_banish_isd(card: Card, deck: list[Card], base_isd: float) -> float:
    """P49-FIX-3·两段式出场路径（GY/BANISH激活卡专用）

    当C的任一效果满足 activation_source ∈ {GY, BANISH} 时，
    C的'可出性'不是'上场即达成'，而是'上场→进目标区域→满足触发条件'的三阶段链条。

    两段合成：ISD_ED = ISD_stage1 × gy_path_reachability
    其中 ISD_stage1 为 base_isd（标准出场难度×10的材料可用性等价）。

    返回值 ∈ [0.0, base_isd]（非GY/BANISH激活卡返回 base_isd，不受影响）。
    """
    from model.card import ActivationSource

    # 检测是否有效果从GY/BANISH发动的
    has_gy_banish_activation = any(
        getattr(eff, 'activation_source', None) in (ActivationSource.GY, ActivationSource.BANISH)
        for eff in card.effects
    )
    if not has_gy_banish_activation:
        return base_isd

    # 第一段：标准ISD（到场上）
    ISD_stage1 = base_isd

    # 第二段：gy_path_reachability
    reachability = calculate_gy_path_reachability(card, deck)

    # 两段合成
    ISD_ED = ISD_stage1 * reachability

    return ISD_ED


# ===== §4.1.2: 召唤方式可用性 (Summon Method Availability) =====


def calculate_summon_method_availability(card: Card, deck: list[Card]) -> float:
    """
    计算额外卡组怪兽的召唤方式可用性（spec §4.1.2）:
    针对融合/同调/超量/链接怪兽，分别检查D中是否满足该类召唤的素材条件。

    返回值 ∈ [0.0, 1.5]，值越大表示该召唤方式在D中越容易满足。
    非额外卡组怪兽返回0.0。
    """
    if card.monster_type not in (MonsterType.FUSION, MonsterType.SYNCHRO,
                                   MonsterType.XYZ, MonsterType.LINK):
        return 0.0

    import re
    availability = 0.0

    if card.monster_type == MonsterType.FUSION:
        # --- 融合 ---
        # 自身有"把自己场上...送入墓地...从额外卡组特殊召唤（视为融合召唤）"效果
        has_self_fusion = any(
            a.type == 'SS_SELF_FROM_EXTRA_DECK' or a.type == 'SELF_FUSION'
            for eff in card.effects
            for a in eff.atoms
        )
        # 也检查效果文本中的自融合模式
        if not has_self_fusion:
            et = card.effect_text or ''
            has_self_fusion = bool(re.search(
                r'(?:把自己场上|从自己场上).{0,30}(?:送入墓地|解放).{0,30}(?:从额外卡组特殊召唤|从额外卡组.*特殊召唤)',
                et
            )) and '视为融合召唤' in et
        if has_self_fusion:
            availability = 1.0  # spec: self-fusion → availability = 1.0

    elif card.monster_type == MonsterType.SYNCHRO:
        # --- 同调 ---
        target_level = card.level or 0
        if target_level > 0:
            # 统计D中的调整怪兽及其等级
            tuners_in_D = [
                m for m in deck
                if m.card_type == CardType.MONSTER and m.is_tuner and m.level is not None
            ]
            non_tuners_in_D = [
                m for m in deck
                if m.card_type == CardType.MONSTER and not m.is_tuner and m.level is not None
            ]
            if tuners_in_D and non_tuners_in_D:
                # 检查能否凑出目标等级
                combos = 0
                for tuner in tuners_in_D:
                    for non_tuner in non_tuners_in_D:
                        if tuner.level + non_tuner.level == target_level:
                            combos += 1
                # 每种组合 +0.05（上限+0.5）
                availability += min(combos * 0.05, 0.5)

            # 有能从卡组/手卡拉出调整的卡 → +0.1 each
            tuner_pullers = 0
            for other in deck:
                if other.name == card.name:
                    continue
                for eff in other.effects:
                    for a in eff.atoms:
                        if a.type and a.type.startswith('SS_FROM_'):
                            # 检查scope是否为调整怪兽
                            for sg in (a.scopes_groups or []):
                                for s in sg:
                                    if s.scope_type == 'TUNER' or (
                                        s.scope_type == 'MONSTER_CARD_TYPE_SINGLE'
                                        and s.value == 'TUNER'
                                    ):
                                        tuner_pullers += 1
                                        break
                                else:
                                    continue
                                break
            # 也检查效果文本中是否含"调整"关键词的特召
            for other in deck:
                if other.name == card.name:
                    continue
                ot = other.effect_text or ''
                if re.search(r'调整.{0,10}(?:特殊召唤|从卡组|从手卡)', ot):
                    tuner_pullers += 1
            availability += tuner_pullers * 0.1

        availability = min(availability, 1.5)

    elif card.monster_type == MonsterType.XYZ:
        # --- 超量 ---
        target_rank = card.rank or 0
        if target_rank > 0:
            # 统计D中每个等级的怪兽数量
            level_counts: dict[int, int] = {}
            for m in deck:
                if m.card_type == CardType.MONSTER and m.level is not None:
                    level_counts[m.level] = level_counts.get(m.level, 0) + 1
            count_at_rank = level_counts.get(target_rank, 0)
            # 若目标Rank = L 且 count(L) ≥ 3 → +0.3
            if count_at_rank >= 3:
                availability += 0.3

        # 有"叠光"类效果的卡 → +0.4
        has_overlay_effect = False
        for other in deck:
            if other.name == card.name:
                continue
            ot = other.effect_text or ''
            if re.search(r'(?:叠放|重叠).{0,10}(?:超量召唤|XYZ召唤)', ot):
                has_overlay_effect = True
                break
            if re.search(r'升阶魔法|RUM|Rank.?Up', ot, re.IGNORECASE):
                has_overlay_effect = True
                break
        if has_overlay_effect:
            availability += 0.4

        availability = min(availability, 1.5)

    elif card.monster_type == MonsterType.LINK:
        # --- 链接 ---
        # 计算D中所有卡的"单卡产场值"（SS + TOKEN），取中位数
        field_values: list[float] = []
        for other in deck:
            val = 0.0
            for eff in other.effects:
                for a in eff.atoms:
                    if a.type == 'SS_TOKEN':
                        val += a.quantity if hasattr(a, 'quantity') and a.quantity else 1.0
                    elif a.type and a.type.startswith('SS_'):
                        val += 1.0  # 每张特召卡至少贡献1场值
            field_values.append(val)

        if field_values:
            sorted_vals = sorted(field_values)
            n = len(sorted_vals)
            median = sorted_vals[n // 2] if n % 2 == 1 else (
                sorted_vals[n // 2 - 1] + sorted_vals[n // 2]
            ) / 2.0
            # 若中位数 ≥ 2 → +0.3；≥ 3 → +0.5
            if median >= 3.0:
                availability += 0.5
            elif median >= 2.0:
                availability += 0.3

        availability = min(availability, 1.5)

    return availability


# ===== §4.1.2.2: 素材可达性 (Material Reachability) =====


def calculate_material_reachability(card: Card, deck: list[Card]) -> float:
    """
    计算额外卡组怪兽的素材可达性（spec §4.1.2.2）:
    分析D中满足各素材约束条件的卡密度，返回原始可达性值（未标准化）。

    包含四个维度：
    1. 命名素材可达性（named_materials）
    2. ATK范围素材可达性（atk_min/atk_max）
    3. 字段素材可达性（archetype_restriction）
    4. 种族/属性约束素材可达性（race_restriction/attribute_restriction）

    返回值 ∈ [0.0, +∞)，由调用方标准化到 [0, 1]。
    """
    mat = card.material_requirement
    if mat is None:
        return 0.0

    material_reachability = 0.0

    # --- 1. 命名素材可达性 ---
    named_materials = mat.named_materials
    if mat.named_material and mat.named_material not in named_materials:
        named_materials = [mat.named_material] + named_materials
    if named_materials:
        for named in named_materials:
            # 检查D中是否有该卡名的卡
            found_in_D = False
            for X in deck:
                if X.name == named:
                    material_reachability += 1.0
                    found_in_D = True
                    break
            # 检查D中是否有卡能检索该命名素材
            has_searcher_for_named = False
            for X in deck:
                if X.name == card.name:
                    continue
                for eff in X.effects:
                    for a in eff.atoms:
                        if a.type and a.type.startswith('SEARCH'):
                            if named in str(a.target or '') or named in str(a.scopes_groups or ''):
                                material_reachability += 1.5
                                has_searcher_for_named = True
                                break
                    if has_searcher_for_named:
                        break
            # 若该命名素材自身可从卡组被检索
            if found_in_D:
                for X in deck:
                    if X.name == named:
                        continue
                    for eff in X.effects:
                        for a in eff.atoms:
                            if a.type and a.type.startswith('SEARCH'):
                                if named in str(a.target or '') or named in str(a.scopes_groups or ''):
                                    material_reachability += 2.0
                                    break
                        else:
                            continue
                        break

    # --- 2. ATK范围素材可达性 ---
    if mat.atk_min is not None or mat.atk_max is not None:
        qualifying_count = 0
        monsters_in_D = [m for m in deck if m.card_type == CardType.MONSTER]
        for X in monsters_in_D:
            atk = X.atk if X.atk != "?" and X.atk is not None else 1500
            if (mat.atk_min is None or atk >= mat.atk_min) and (mat.atk_max is None or atk <= mat.atk_max):
                qualifying_count += 1
        material_reachability += min(3.0, qualifying_count) * 0.5  # 最多+1.5

    # --- 3. 字段素材可达性 ---
    if mat.archetype_restriction:
        arch_count = sum(
            1 for c in deck
            if c.card_type == CardType.MONSTER
            and mat.archetype_restriction in c.archetypes
        )
        material_reachability += min(2.0, arch_count * 0.4)

    # --- 4. 种族/属性约束素材可达性 ---
    if mat.race_restriction or mat.attribute_restriction:
        qualifying = 0
        for X in deck:
            if X.card_type != CardType.MONSTER:
                continue
            race_ok = not mat.race_restriction or X.race == mat.race_restriction
            attr_ok = not mat.attribute_restriction or X.attribute == mat.attribute_restriction
            if race_ok and attr_ok:
                qualifying += 1
        material_reachability += min(2.0, qualifying * 0.3)

    return material_reachability


def calculate_material_reachability_normalized(card: Card, deck: list[Card]) -> float:
    """
    计算标准化素材可达性（spec §4.1.2.2）:
    material_reachability_normalized = clamp(material_reachability / 5.0, 0, 1)

    返回值 ∈ [0, 1]。
    """
    raw = calculate_material_reachability(card, deck)
    from utils import clamp as _clamp
    return _clamp(raw / 5.0, 0.0, 1.0)


def calculate_material_availability(
    card: Card,
    deck: list[Card],
    specificity: float = 1.0,
    summon_method_avail: float | None = None,
) -> float:
    """
    计算额外卡组怪兽的综合素材可用性（spec §4.1.2.2）:

    material_availability =
        (specificity × 0.3 + summon_method_availability × 0.4 + material_reachability_normalized × 0.3)
        × (1 if 该卡有自己的特殊召唤手段 else 0.5)
        × (1 if 该卡无SUMMON_RULE约束 else 1.0)

    参数:
        card: 目标额外卡组怪兽
        deck: 卡组
        specificity: 素材约束specificity（由MaterialRequirement.specificity提供）
        summon_method_avail: 召唤方式可用性（若为None则自动计算）

    返回值 ∈ [0.0, 1.0]。
    """
    # summon_method_availability
    if summon_method_avail is None:
        sma = calculate_summon_method_availability(card, deck)
    else:
        sma = summon_method_avail
    # sma ∈ [0.0, 1.5]，映射到[0.0, 1.0]以参与加权
    sma_normalized = min(sma / 1.5, 1.0)

    # material_reachability_normalized
    mrn = calculate_material_reachability_normalized(card, deck)

    # 基础加权
    availability = specificity * 0.3 + sma_normalized * 0.4 + mrn * 0.3

    # 自己有特殊召唤手段 → 不折扣；否则 ×0.5
    has_self_ss = any(
        a.type in ('SS_SELF_FROM_HAND', 'SS_SELF_FROM_GY', 'SS_SELF_FROM_HAND_GY',
                   'SS_SELF_FROM_BANISH', 'SS_SELF_FROM_PENDULUM_ZONE',
                   'SS_SELF_FROM_EXTRA_DECK')
        for eff in card.effects
        for a in eff.atoms
    )
    if not has_self_ss:
        availability *= 0.5

    # SUMMON_RULE约束已在specificity和material_reachability中体现，此处维持×1.0
    # （保留公式结构供future refinement）

    from utils import clamp as _clamp
    return _clamp(availability, 0.0, 1.0)


# ===== §4.1.2: 灵摆召唤可出性 =====


def calculate_pendulum_summon_availability(card: Card, deck: list[Card]) -> float:
    """
    灵摆召唤的可出性（spec §4.1.2）:
    灵摆召唤的可出性 = 0.7（基础）+ 0.3 × (D中有灵摆刻度能凑出目标等级的灵摆卡数 / D中灵摆卡总数)

    返回值 ∈ [0.0, 1.0]，仅在card是灵摆怪兽时有效（非灵摆怪兽返回0.0）。
    """
    if card.pendulum_scale is None:
        return 0.0

    total_pendulum = sum(
        1 for c in deck
        if c.pendulum_scale is not None
    )
    if total_pendulum == 0:
        return 0.7  # 基础值，无其他灵摆卡也能放置自身

    target_level = card.level or 4
    qualifying_pendulum = 0
    for c in deck:
        if c.pendulum_scale is not None:
            # 灵摆怪兽有左右两个刻度
            left_raw = getattr(c, 'pendulum_left', None)
            right_raw = getattr(c, 'pendulum_right', None)
            if left_raw is not None and right_raw is not None:
                left_val = left_raw if isinstance(left_raw, (int, float)) else left_raw
                right_val = right_raw if isinstance(right_raw, (int, float)) else right_raw
                # 灵摆刻度能凑出目标等级：左刻度 < target_level < 右刻度
                if left_val < target_level < right_val:
                    qualifying_pendulum += 1
            else:
                # 仅有单刻度值（如pendulum_scale），无法区分左右
                # 保守估计：每个灵摆卡有50%概率能凑出目标等级
                qualifying_pendulum += 0.5

    ratio = qualifying_pendulum / max(total_pendulum, 1)
    return 0.7 + 0.3 * ratio


# ===== §4.2: EDA — 额外卡组怪兽的独立检索/召唤可达性 =====

def calculate_extra_deck_accessibility(card: Card, deck: list[Card]) -> float:
    """
    §4.2 EDA: 额外卡组怪兽的独立检索/召唤可达性（Extra Deck Accessibility）

    对于 card_type == MONSTER 且 monster_type ∈ {FUSION, SYNCHRO, XYZ, LINK} 的额外卡组怪兽，
    独立计算其从额外卡组的可达性路径。

    P38·G5/P39-2修复：PENDULUM 怪兽也可通过此函数计算其"灵摆刻度路径"的可达性，
    在 SEARCH_ACC 中取 max(主卡组检索结果, EDA) 以体现其双路径特性。
    见 spec "在 SEARCH_ACC 中整合 EDA" 异常：monster_type == PENDULUM 且可同时作为怪兽和灵摆刻度。

    返回值是原始EDA得分（非标准化），由调用方映射到适当范围。

    公式（额外卡组怪兽）:
    - 直接从额外卡组特殊召唤（无视正规手续）：+3.5
    - 从额外卡组加入手卡：+2.5
    - 字段检索（SEARCH_ARCHETYPE）：+1.5
    - 素材凑齐便利度（同等级/同种族/同属性）：+0.3 per matching card

    公式（PENDULUM 怪兽）:
    - 基础灵摆刻度放置可达性：+1.5（从手卡直接放置到灵摆区）
    - 从卡组直接放置到灵摆区：+3.0 per matching effect
    - 检索到手卡用于放置：+2.0 per matching effect
    - 同等级区间灵摆卡便利度：+0.3 per compatible scale
    """
    # 先处理额外卡组怪兽类型
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        return _calculate_extra_deck_eda(card, deck)
    # PENDULUM 怪兽：灵摆刻度路径EDA
    if card.card_type == CardType.MONSTER and card.monster_type == MonsterType.PENDULUM:
        return _calculate_pendulum_eda(card, deck)
    return 0.0

    eda = 0.0
    is_xyz = card.monster_type == MonsterType.XYZ
    is_synchro = card.monster_type == MonsterType.SYNCHRO
    is_fusion = card.monster_type == MonsterType.FUSION
    is_link = card.monster_type == MonsterType.LINK

    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for atom in eff.atoms:
                # --- 1. 直接从额外卡组特殊召唤（无视正规手续） ---
                # SS_SELF_FROM_EXTRA_DECK 或 SS_FROM_EXTRA_DECK
                if atom.type in ('SS_SELF_FROM_EXTRA_DECK', 'SS_FROM_EXTRA_DECK'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        # 检查范围是否匹配C
                        if _eda_scope_matches(atom, card):
                            eda += 3.5

                # --- 2. 从额外卡组加入手卡 ---
                if atom.type and atom.type.startswith('SEARCH'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        if _eda_scope_matches(atom, card):
                            eda += 2.5

                # --- 3. 字段检索（SEARCH_ARCHETYPE） ---
                if atom.type == 'SEARCH_ARCHETYPE':
                    if _eda_scope_matches(atom, card):
                        eda += 1.5

    # --- 4. 素材凑齐便利度 ---
    if is_xyz and card.rank is not None:
        # 同等级怪兽：每张可被通常召唤/特召上场的同等级怪兽 +0.3
        for other in deck:
            if other.name == card.name:
                continue
            if getattr(other, 'level', 0) == card.rank and other.card_type == CardType.MONSTER:
                # 检查是否能被通常召唤/特召（非额外卡组怪兽的默认条件）
                if other.monster_type not in (MonsterType.FUSION, MonsterType.SYNCHRO,
                                              MonsterType.XYZ, MonsterType.LINK):
                    eda += 0.3

    if is_synchro:
        # 调整怪兽（Tuner）：每张调整若能在D中找到另一张卡凑出C的等级，EDA += 0.3
        # 非调整素材：每张同等级/同种族可做素材的怪兽 +0.3
        mat = card.material_requirement
        if mat is not None:
            c_level = getattr(card, 'level', None) or 0
            for other in deck:
                if other.name == card.name:
                    continue
                if other.card_type != CardType.MONSTER:
                    continue
                # Tuner素材：检查该调整能否与D中某卡凑出C的等级
                if getattr(other, 'is_tuner', False) and other.monster_type not in (
                    MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
                ):
                    tuner_level = getattr(other, 'level', None)
                    if tuner_level is not None and c_level > 0:
                        # 检查D中是否存在另一张卡，其等级 + tuner_level == c_level
                        need = c_level - tuner_level
                        if need > 0:
                            has_matching = any(
                                x.name != other.name and x.name != card.name
                                and x.card_type == CardType.MONSTER
                                and getattr(x, 'level', 0) == need
                                for x in deck
                            )
                            if has_matching:
                                eda += 0.3
                # 非调整素材：同种族
                if mat.race_restriction and other.race == mat.race_restriction:
                    if not getattr(other, 'is_tuner', False):
                        eda += 0.3
                # 等级匹配
                if mat.level_min is not None and mat.level_max is not None:
                    if other.level is not None and mat.level_min <= other.level <= mat.level_max:
                        if not getattr(other, 'is_tuner', False):
                            eda += 0.15

    return eda


def _calculate_pendulum_eda(card: Card, deck: list[Card]) -> float:
    """
    §4.2 EDA (PENDULUM分支): 灵摆怪兽的灵摆刻度路径可达性

    衡量C作为灵摆刻度被成功放置/利用的容易程度，供 SEARCH_ACC 取 max。
    """
    eda = 1.5  # 基础：从手卡直接放置到灵摆区

    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for atom in eff.atoms:
                if atom.type is None:
                    continue
                # 从卡组直接放置到灵摆区
                if atom.type == 'PLACE_FROM_DECK' or atom.type == 'PLACE_FROM_DECK_GY':
                    target_locs = getattr(atom, 'target_location', '') or ''
                    source_locs = atom.source_locations or set()
                    if ('PENDULUM_ZONE' in target_locs or
                        any('PENDULUM' in str(s).upper() for s in source_locs)):
                        if _eda_scope_matches(atom, card):
                            eda += 3.0
                # 检索到手卡（可用于放置灵摆刻度）
                if atom.type.startswith('SEARCH'):
                    if _eda_scope_matches(atom, card):
                        eda += 2.0
                # 从额外卡组特召灵摆怪兽（灵摆召唤支持）
                if atom.type in ('SS_FROM_EXTRA_DECK',):
                    if 'PENDULUM_SUMMON' in str(atom.source_locations).upper() or \
                       atom.type == 'SS_FROM_EXTRA_DECK':
                        if _eda_scope_matches(atom, card):
                            eda += 2.5

    # 同等级区间灵摆卡便利度：其他灵摆卡能否与C凑出有效刻度
    target_level = card.level or 4
    for other in deck:
        if other.name == card.name:
            continue
        if other.pendulum_scale is not None:
            left_raw = getattr(other, 'pendulum_left', None)
            right_raw = getattr(other, 'pendulum_right', None)
            if left_raw is not None and right_raw is not None:
                left_val = left_raw if isinstance(left_raw, (int, float)) else 0
                right_val = right_raw if isinstance(right_raw, (int, float)) else 13
                # 其他灵摆卡能凑出包含target_level的区间
                if left_val < target_level < right_val:
                    eda += 0.3
            elif getattr(other, 'pendulum_scale', 0) is not None:
                ps = getattr(other, 'pendulum_scale', 0)
                if isinstance(ps, (int, float)):
                    if ps < target_level:
                        eda += 0.15

    return eda


def _calculate_extra_deck_eda(card: Card, deck: list[Card]) -> float:
    """
    §4.2 EDA (额外卡组怪兽分支): 原始额外卡组怪兽的独立检索/召唤可达性
    """
    eda = 0.0
    is_xyz = card.monster_type == MonsterType.XYZ
    is_synchro = card.monster_type == MonsterType.SYNCHRO
    is_fusion = card.monster_type == MonsterType.FUSION
    is_link = card.monster_type == MonsterType.LINK

    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for atom in eff.atoms:
                # --- 1. 直接从额外卡组特殊召唤（无视正规手续） ---
                if atom.type in ('SS_SELF_FROM_EXTRA_DECK', 'SS_FROM_EXTRA_DECK'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        if _eda_scope_matches(atom, card):
                            eda += 3.5

                # --- 2. 从额外卡组加入手卡 ---
                if atom.type and atom.type.startswith('SEARCH'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        if _eda_scope_matches(atom, card):
                            eda += 2.5

                # --- 3. 字段检索（SEARCH_ARCHETYPE） ---
                if atom.type == 'SEARCH_ARCHETYPE':
                    if _eda_scope_matches(atom, card):
                        eda += 1.5

    # --- 4. 素材凑齐便利度 ---
    if is_xyz and card.rank is not None:
        for other in deck:
            if other.name == card.name:
                continue
            if getattr(other, 'level', 0) == card.rank and other.card_type == CardType.MONSTER:
                if other.monster_type not in (MonsterType.FUSION, MonsterType.SYNCHRO,
                                              MonsterType.XYZ, MonsterType.LINK):
                    eda += 0.3

    if is_synchro:
        mat = card.material_requirement
        if mat is not None:
            c_level = getattr(card, 'level', None) or 0
            for other in deck:
                if other.name == card.name:
                    continue
                if other.card_type != CardType.MONSTER:
                    continue
                if getattr(other, 'is_tuner', False) and other.monster_type not in (
                    MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
                ):
                    tuner_level = getattr(other, 'level', None)
                    if tuner_level is not None and c_level > 0:
                        need = c_level - tuner_level
                        if need > 0:
                            has_matching = any(
                                x.name != other.name and x.name != card.name
                                and x.card_type == CardType.MONSTER
                                and getattr(x, 'level', 0) == need
                                for x in deck
                            )
                            if has_matching:
                                eda += 0.3
                if mat.race_restriction and other.race == mat.race_restriction:
                    if not getattr(other, 'is_tuner', False):
                        eda += 0.3
                if mat.level_min is not None and mat.level_max is not None:
                    if other.level is not None and mat.level_min <= other.level <= mat.level_max:
                        if not getattr(other, 'is_tuner', False):
                            eda += 0.15

    return eda


def _eda_scope_matches(atom: AtomEffect, card: Card) -> bool:
    """检查atom的范围是否匹配card（EDA内部辅助函数）

    ScopeGroup 之间为 OR 关系，任一 ScopeGroup 全部满足 → 整体满足
    ScopeGroup 内所有 scope 条件必须同时满足（AND 语义）
    """
    if not atom.scopes_groups:
        return True  # 无范围限制 → 匹配

    card_type_name = card.card_type.name  # "MONSTER" / "SPELL" / "TRAP"
    for sg in atom.scopes_groups:
        all_match = True
        for s in sg:
            st = getattr(s, 'scope_type', '')
            sv = getattr(s, 'value', '')
            if st == 'ARCHETYPE' or st == 'ARCHETYPE_MONSTER' or st == 'ARCHETYPE_CARD':
                if sv not in card.archetypes:
                    all_match = False
                    break
            elif st == 'EXACT_NAME':
                if sv != getattr(card, 'name', ''):
                    all_match = False
                    break
            elif st == 'CARD_TYPE':
                # 匹配卡片类型：MONSTER / SPELL / TRAP（中文别名由parser转为英文值）
                if sv == 'MONSTER' and card_type_name == 'MONSTER':
                    pass  # 匹配
                elif sv == 'SPELL' and card_type_name == 'SPELL':
                    pass  # 匹配
                elif sv == 'TRAP' and card_type_name == 'TRAP':
                    pass  # 匹配
                else:
                    all_match = False
                    break
            elif st == 'RACE':
                if sv != getattr(card, 'race', ''):
                    all_match = False
                    break
            elif st == 'ATTRIBUTE':
                if sv != getattr(card, 'attribute', ''):
                    all_match = False
                    break
            elif st == 'LEVEL_EXACT':
                lv = getattr(card, 'level', None) or getattr(card, 'rank', None) or 0
                if str(lv) != sv:
                    all_match = False
                    break
            elif st == 'MONSTER_CARD_TYPE' or st == 'MONSTER_CARD_TYPE_SINGLE':
                MONSTER_TYPE_CN_TO_ENUM = {
                    "通常怪兽": "NORMAL", "效果怪兽": "EFFECT",
                    "融合怪兽": "FUSION", "同调怪兽": "SYNCHRO",
                    "超量怪兽": "XYZ", "链接怪兽": "LINK",
                    "连接怪兽": "LINK", "仪式怪兽": "RITUAL",
                    "灵摆怪兽": "PENDULUM",
                }
                enum_val = MONSTER_TYPE_CN_TO_ENUM.get(sv, sv.upper())
                if card.monster_type is None or card.monster_type.name != enum_val:
                    all_match = False
                    break
            elif st == 'ABILITY':
                ability_map = {
                    'SPIRIT': getattr(card, 'is_spirit', False) or getattr(card, 'inferred_spirit', False),
                    'TUNER': getattr(card, 'is_tuner', False),
                    'GEMINI': getattr(card, 'is_gemini', False),
                    'FLIP': getattr(card, 'is_flip', False),
                    'TOON': getattr(card, 'is_toon', False),
                    'UNION': getattr(card, 'is_union', False),
                }
                if not ability_map.get(sv, False):
                    all_match = False
                    break
            elif st == 'ANY_MONSTER':
                if card_type_name != 'MONSTER':
                    all_match = False
                    break
            elif st == 'ANY_CARD':
                pass  # 任意卡片均匹配
            # 其他scope类型：默认允许通过
        if all_match:
            return True
    return False