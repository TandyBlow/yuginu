"""_cond_table — 由 acc.py 拆出"""
from database.card_db import TYPE_MONSTER, TYPE_SPELL
import re
from typing import List, Optional
from model.card import effect_heads
from model.card import Card, TriggerCondition, ROW_MAIN, TargetType, AmplificationConditionType, iter_effect_groups_full, meta_value, declaration_atoms_by_type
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

    # ===== §4.3/§4.3.1 场上条件扣分（FIELD_PRESENCE_REQUIREMENT 原子读，4b-7） =====
    # 发射端 parser/_cond_atoms.py 按 combined_text(cdesc+ROW_MAIN条件句) 复刻旧扫描
    # （含跨效果假阳性如 18548966）；密度型 region_prefixed 排除已在发射端标注。
    for fp in declaration_atoms_by_type(card, 'FIELD_PRESENCE_REQUIREMENT'):
        p = fp.declaration_payload
        kind = p.get('kind')
        if kind == 'NO_MONSTER':
            total += 1.0
        elif kind == 'CARD_TYPE':
            total += 1.0
        elif kind == 'OPP_NO_MONSTER':
            total += 1.5
        elif kind in ('RACE_N', 'RACE', 'LEVEL_RACE', 'ATTR_N', 'ATTR', 'ARCH_N', 'ARCH', 'SUMMON_TYPE', 'LEVEL'):
            if p.get('region_prefixed'):
                continue
            if kind == 'RACE_N':
                total += (3.0 - p.get('quantity', 0) * 0.5) - _monster_density('RACE', p.get('scope', '')) * 2.0
            elif kind == 'RACE':
                total += 2.5 - _monster_density('RACE', p.get('scope', '')) * 2.0
            elif kind == 'LEVEL_RACE':
                base = 2.5 + (0.5 if p.get('level', 0) >= 7 else 0)
                total += base - _monster_density('RACE', p.get('scope', '')) * 2.0
            elif kind == 'ATTR_N':
                total += (3.0 - p.get('quantity', 0) * 0.5) - _monster_density('ATTRIBUTE', p.get('scope', '')) * 2.0
            elif kind == 'ATTR':
                total += 2.5 - _monster_density('ATTRIBUTE', p.get('scope', '')) * 2.0
            elif kind == 'ARCH_N':
                total += (2.5 - p.get('quantity', 0) * 0.3) - _monster_density('ARCHETYPE', p.get('scope', '')) * 2.5
            elif kind == 'ARCH':
                total += 2.2 - _monster_density('ARCHETYPE', p.get('scope', '')) * 2.5
            elif kind == 'SUMMON_TYPE':
                _st = {'FUSION': TYPE_FUSION, 'SYNCRO': TYPE_SYNCHRO, 'XYZ': TYPE_XYZ}[p.get('summon_type', 'XYZ')]
                total += 1.0 - _summon_type_density(_st) * 1.5
            elif kind == 'LEVEL':
                monster_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
                level_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER and c.clevel == p.get('level', 0))
                d = level_count / max(monster_count, 1)
                total += 1.5 - d * 2.0
        elif kind in ('HAND', 'GY', 'HAND_GY', 'PENDULUM'):
            d = _density(p.get('scope_type', 'RACE'), p.get('scope', ''))
            base = 1.5 if kind == 'HAND' else 1.0
            total += base - d * 1.5
            if p.get('quantity', 1) >= 2:
                total += (p['quantity'] - 1) * (0.3 if kind == 'HAND' else 0.2)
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
    if re.search(r'将手卡全部丢弃才能发动|把手卡全部丢弃才能发动', combined_text):
        total += 4.0
    if re.search(r'将自己场上怪兽全部解放才能发动|把自己场上怪兽全部解放才能发动', combined_text):
        total += 3.5
    if re.search(r'不能通常召唤[。，].{0,30}从自己墓地把.{0,10}除外[可]?[以]?特殊召唤', combined_text):
        total += 1.0
    if re.search(r'(?:我方的|自己的)?(?:准备阶段|结束阶段).{0,20}才能发动', combined_text):
        total += 2.0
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
    m = re.search(r'自己场上有「([^」]+)」怪兽存在的场合[，,].{0,20}这张卡从灵摆区特殊召唤', combined_text)
    if m:
        arch = m.group(1)
        d = _density('ARCHETYPE', arch)
        total += 2.0 - d * 2.0
    return total
from probability_tables import ZONE_OCCUPANCY_PROBS
