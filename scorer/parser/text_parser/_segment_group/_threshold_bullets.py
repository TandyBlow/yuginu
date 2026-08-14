"""_threshold_bullets — ●N张以上/以下/至M张 阈值分支解析 (从 _segment_group.py 拆出)"""

import re
from typing import List, Optional
from model.card import Card, EffectMeta, ConditionalAtomGroup, ThresholdSource
from parser.atom_extractor import extract_atoms

from .._effect import _parse_single_effect


def _try_parse_threshold_bullets(card: Card, text: str) -> Optional[List[EffectMeta]]:
    """尝试按阈值分支模式解析●子弹。

    匹配 ●N张以上/以下 / ●N至M张 / ●N张 的模式，
    将各分支解析为ConditionalAtomGroup存入单个Effect。

    Returns:
        [EffectMeta] 若匹配成功; None 若非阈值子弹（由调用方继续普通bullet解析）。
    """
    # 匹配 ●N张以上 / ●N张以下 / ●N至M张 / ●N张 的阈值分支模式
    bullet_matches = list(re.finditer(
        r'[●\*](\d+)(?:至(\d+))?张(?:以上|以下)?[：:](.+?)(?=[●\*]|$)',
        text, re.DOTALL
    ))

    if not bullet_matches:
        return None

    # 前段文本：第一个●/*之前的内容（含"那之后"之前的部分）
    preceding_text = re.split(r'[●\*]', text)[0] if re.search(r'[●\*]', text) else text

    groups = []
    for m in bullet_matches:
        threshold_str = m.group(1)
        threshold_max_str = m.group(2)
        bt = m.group(3)
        full_match_text = m.group(0)

        threshold = int(threshold_str)
        threshold_max = int(threshold_max_str) if threshold_max_str else None

        # 确定比较方式
        comparator = "gte"  # 默认 ≥
        if threshold_max is not None:
            comparator = "range"  # N至M张 (N ≤ count ≤ M)
        elif '以下' in full_match_text:
            comparator = "lte"    # N张以下 (count ≤ N)

        atoms = extract_atoms(bt.strip(), card)
        has_optional = '可以' in bt
        # 阈值来源推断：检查前段文本（"那之后"之前），而非子弹文本
        threshold_source = ThresholdSource.PRECEDING_COUNT
        if '破坏' in preceding_text:
            threshold_source = ThresholdSource.PRECEDING_DESTROY_COUNT
        elif '特殊召唤' in preceding_text:
            threshold_source = ThresholdSource.PRECEDING_SPECIAL_SUMMON_COUNT
        elif '送去墓地' in preceding_text:
            threshold_source = ThresholdSource.PRECEDING_SENT_TO_GY_COUNT
        groups.append(ConditionalAtomGroup(
            threshold=threshold,
            threshold_max=threshold_max,
            comparator=comparator,
            atoms=atoms,
            has_optional=has_optional,
            threshold_source=threshold_source,
        ))

    e = _parse_single_effect(card, text, 1)
    if e:
        e.conditional_groups = groups
        # 原子效果移至conditional_groups，但同时存入e.atoms
        # 使len(e.atoms)等检查能正确感知到原子存在，避免ANOMALY_EMPTY_ATOMS
        e.atoms = []
        for _g in groups:
            e.atoms.extend(_g.atoms)
        return [e]
    return []
