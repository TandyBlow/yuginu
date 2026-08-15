"""_cond_table — 由 acc.py 拆出"""
from database.card_db import TYPE_MONSTER, TYPE_SPELL
import re
from typing import List, Optional
from model.card import effect_heads
from model.card import Card, TriggerCondition, ROW_MAIN, TargetType, AmplificationConditionType, iter_effect_groups_full, meta_value
from database.card_db import TYPE_SYNCHRO, TYPE_FUSION, TYPE_XYZ, TYPE_RITUAL
from utils import clamp
from ._isd_small_b import _detect_implicit_zone_condition
def _calculate_cond_table_penalty(card: Card, deck: List[Card]) -> float:
    """
    §4.3 COND扣分表 — 从效果文本中检测各类发动条件并计算扣分总和。
    COND = 10 - Σ(条件扣分)，此处返回 Σ(条件扣分)。
    与 trigger_condition 扣分（-1.5/-2.0）和 implicit_zone_condition 扣分无关不重叠。
    """
    total = 0.0
    combined_text = card.cdesc
    for m in effect_heads(card, ROW_MAIN):
        if m.condition_text:
            combined_text += ' ' + m.condition_text
    def _density(scope_type: str, scope_value: str) -> float:
        """估算 D 中满足 scope 的卡占比"""
        if not deck:
            return 0.0
        count = 0
        for c in deck:
            if scope_type == 'ARCHETYPE' and scope_value in c.carchetypes:
                count += 1
            elif scope_type == 'RACE' and scope_value in c.crace:
                count += 1
            elif scope_type == 'ATTRIBUTE' and scope_value in c.cattr:
                count += 1
        return count / len(deck)

    def _monster_density(scope_type: str, scope_value: str) -> float:
        """§4.3.1: p = D中满足该条件的怪兽数 / D中怪兽总数"""
        monster_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
        if monster_count == 0:
            return 0.0
        count = 0
        for c in deck:
            if not (c.ctype & TYPE_MONSTER):
                continue
            if scope_type == 'ARCHETYPE' and scope_value in c.carchetypes:
                count += 1
            elif scope_type == 'RACE' and scope_value in c.crace:
                count += 1
            elif scope_type == 'ATTRIBUTE' and scope_value in c.cattr:
                count += 1
        return count / monster_count

    def _summon_type_density(monster_type) -> float:
        """§4.3.1: D中超量/同调/融合怪兽占比"""
        monster_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
        if monster_count == 0:
            return 0.0
        return sum(1 for c in deck if c.ctype & monster_type) / monster_count

    def _is_region_prefixed(start: int) -> bool:
        """排除"这张卡在手卡/墓地/手卡·墓地/灵摆区存在"或"这张卡在除外状态"区域前缀，
        这些前缀由 §4.3 区域行单独计分，避免场上条件行重复计数"""
        prefix = combined_text[max(0, start - 16):start]
        return bool(
            re.search(r'这张卡在(?:手卡|墓地|灵摆区|手卡·墓地)[·,，]?存在', prefix)
            or re.search(r'这张卡在除外状态[·,，]?', prefix)
        )
    if re.search(r'自己场上没有怪兽存在的场合才能发动', combined_text):
        total += 1.0
    # ===== §4.3.1 场上条件扣分（CONDITIONAL_IGNITION）=====
    # penalty = base - p × relief，p = count_matching_in_D / total_monsters_in_D
    # 种族: base = 3.0 - N*0.5, relief = p*2.0
    m = re.search(r'自己场上有([一-鿟]+族)怪兽(\d+)只以上(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        race = m.group(1)
        n = int(m.group(2))
        d = _monster_density('RACE', race)
        total += (3.0 - n * 0.5) - d * 2.0
    m = re.search(r'自己场上有(\d+)星以上的([一-鿟]+族)怪兽(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        level_threshold = int(m.group(1))
        race = m.group(2)
        d = _monster_density('RACE', race)
        base_penalty = 3.0 - 0.5
        if level_threshold >= 7:
            base_penalty += 0.5  # 等级门槛附加
        total += base_penalty - d * 2.0
    m = re.search(r'自己场上有([一-鿟]+族)怪兽(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        race = m.group(1)
        d = _monster_density('RACE', race)
        total += (3.0 - 0.5) - d * 2.0
    # 属性: base = 3.0 - N*0.5, relief = p*2.0
    m = re.search(r'自己场上有([光暗地水炎风神])属性怪兽(\d+)只以上(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        attr = m.group(1)
        n = int(m.group(2))
        d = _monster_density('ATTRIBUTE', attr)
        total += (3.0 - n * 0.5) - d * 2.0
    m = re.search(r'自己场上有([光暗地水炎风神])属性怪兽(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        attr = m.group(1)
        d = _monster_density('ATTRIBUTE', attr)
        total += (3.0 - 0.5) - d * 2.0
    # 字段: base = 2.5 - N*0.3, relief = p*2.5
    m = re.search(r'自己场上有「([^」]+)」怪兽(\d+)只以上(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        arch = m.group(1)
        n = int(m.group(2))
        d = _monster_density('ARCHETYPE', arch)
        total += (2.5 - n * 0.3) - d * 2.5
    m = re.search(r'自己场上有「([^」]+)」怪兽(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        arch = m.group(1)
        d = _monster_density('ARCHETYPE', arch)
        total += (2.5 - 0.3) - d * 2.5
    # 超量/同调/融合: base = 1.0, relief = p*1.5
    m = re.search(r'自己场上有(?:超量|XYZ|同调|融合)(?:怪兽)?(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        if '同调' in m.group(0):
            d = _summon_type_density(TYPE_SYNCHRO)
        elif '融合' in m.group(0):
            d = _summon_type_density(TYPE_FUSION)
        else:
            d = _summon_type_density(TYPE_XYZ)
        total += 1.0 - d * 1.5
    # 特定等级: base = 1.5, relief = p*2.0（p为D中该等级怪兽占比）
    m = re.search(r'自己场上有(\d+)星(?:以上|以下)?的?怪兽(?:存在)?的场合才能发动', combined_text)
    if m and not _is_region_prefixed(m.start()):
        lv = int(m.group(1))
        monster_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
        level_count = sum(1 for c in deck
                          if c.ctype & TYPE_MONSTER and c.clevel == lv)
        d = level_count / max(monster_count, 1)
        total += 1.5 - d * 2.0
    if re.search(r'自己场上有(?:魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡)存在的场合才能发动', combined_text):
        total += 1.0
    if re.search(r'自己手卡[是]?0张的场合才能发动', combined_text):
        total += 3.0
    if re.search(r'自己基本分比对方少的场合才能发动', combined_text):
        total += 1.5
    if re.search(r'自己基本分[是]?1000以下的场合才能发动', combined_text):
        total += 3.0
    if re.search(r'自己墓地(?:有|有\d+张以上).{0,5}卡的场合才能发动', combined_text):
        total += 1.0
    m = re.search(r'自己墓地有「([^」]+)」(.{0,15})卡存在的场合', combined_text)
    if m:
        arch = m.group(1)
        d = _density('ARCHETYPE', arch)
        # P44·DIV-1: 字段+卡片类型+区域的三维复合条件扣分
        card_desc = m.group(2).strip()
        if '仪式魔法' in card_desc:
            arch_ritual_count = sum(1 for c in deck
                                    if arch in c.carchetypes
                                    and c.ctype & TYPE_SPELL
                                    and (c.ctype & TYPE_RITUAL))
            if arch_ritual_count == 0:
                penalty = 4.5  # 完全不可满足
            else:
                penalty = 2.5 - d * 2.0
            total += penalty
        else:
            total += 1.0
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        targets_how = meta_value(full, 'TARGETS_HOW', TargetType.NOT_APPLICABLE)
        if targets_how and 'OBJECT' in str(targets_how):
            condition_text = ' '.join(filter(None, [m.condition_text, card.cdesc or '']))
            if re.search(r'自己墓地(?:有|有\d+张以上).{0,5}卡的场合才能发动', condition_text):
                continue
            for atom in atoms:
                if atom.scopes_groups:
                    for sg in atom.scopes_groups:
                        for s in sg:
                            st = getattr(s, 'scope_type', '')
                            if st == 'LOCATION' and getattr(s, 'value', '') in ('GY', 'GRAVE'):
                                n = int(atom.quantity) if atom.quantity >= 1 else 1
                                if n >= 3:
                                    penalty = 1.0 * (n / 5.0) ** 0.5
                                    total += penalty
                                else:
                                    total += 0.5
                                break
    if re.search(r'从游戏中除外的自己的卡.{0,10}(?:\d+张以上|存在的场合)', combined_text):
        total += 2.0
    # §4.3: "这张卡在除外状态，[条件]的场合才能发动" → -1.5
    # 区别于上一行"除外区的自己的卡"条件：此处限定"这张卡"自身处于除外状态
    if re.search(r'这张卡在除外状态.{0,40}的场合才能发动', combined_text):
        total += 1.5
    if re.search(r'对方场上有怪兽存在[，,].{0,10}自己场上没有怪兽存在的场合', combined_text):
        total += 1.5
    if re.search(r'将手卡全部丢弃才能发动|把手卡全部丢弃才能发动', combined_text):
        total += 4.0
    if re.search(r'将自己场上怪兽全部解放才能发动|把自己场上怪兽全部解放才能发动', combined_text):
        total += 3.5
    if re.search(r'不能通常召唤[。，].{0,30}从自己墓地把.{0,10}除外[可]?[以]?特殊召唤', combined_text):
        total += 1.0
    if re.search(r'(?:我方的|自己的)?(?:准备阶段|结束阶段).{0,20}才能发动', combined_text):
        total += 2.0
    m = re.search(r'这张卡在手卡存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        penalty = 1.5
        d = _density(scope_type, clean_val)
        total += penalty - d * 1.5
        if n >= 2:
            total += (n - 1) * 0.3
    m = re.search(r'这张卡在墓地存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        penalty = 1.0
        d = _density(scope_type, clean_val)
        total += penalty - d * 1.5
        if n >= 2:
            total += (n - 1) * 0.2
    m = re.search(r'这张卡在手卡·墓地存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        penalty = 1.0
        d = _density(scope_type, clean_val)
        total += penalty - d * 1.5
        if n >= 2:
            total += (n - 1) * 0.2
    if re.search(r'只使用仪式怪兽作仪式召唤的这张卡', combined_text):
        total += 2.0
    if re.search(r'只使用通常怪兽作仪式召唤的这张卡', combined_text):
        total += 1.5
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        ce = meta_value(full, 'CONDITIONAL_ENHANCEMENT', None)
        if (ce is not None
                and ce.amplification_condition.condition_type == AmplificationConditionType.MATERIAL_CONDITION):
            P = ce.P_amplification_condition_met
            if P <= 0:
                P = 0.30  # 默认值
            total += 1.0 + (1.0 - P) * 3.0
    m = re.search(r'这张卡在灵摆区存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        d = _density(scope_type, clean_val)
        total += 1.0 - d * 1.5
        if n >= 2:
            total += (n - 1) * 0.2
    m = re.search(r'自己场上有「([^」]+)」怪兽存在的场合[，,].{0,20}这张卡从灵摆区特殊召唤', combined_text)
    if m:
        arch = m.group(1)
        d = _density('ARCHETYPE', arch)
        total += 2.0 - d * 2.0
    return total
from probability_tables import ZONE_OCCUPANCY_PROBS
