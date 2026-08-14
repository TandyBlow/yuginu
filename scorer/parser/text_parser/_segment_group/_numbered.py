"""_numbered — 按编号①-⑳切分文本为独立Effect列表 (从 _segment_group.py 拆出)"""

import re
from typing import List
from model.card import Card, EffectMeta

from .._effect import _parse_single_effect


def _parse_numbered(card: Card, text: str) -> List[EffectMeta]:
    """按编号①-⑳切分文本为独立Effect列表。"""
    segments = re.split(r'(?=[①-⑳])', text)
    segments = [s.strip() for s in segments if s.strip()]
    if not segments and text:
        segments = [text]
    return [e for i, s in enumerate(segments)
            for e in [_parse_single_effect(card, s, i + 1)] if e]
