"""constants — 由 anaphoric_resolver.py 拆出"""

import re
import logging
from typing import Optional
from model.card import AtomEffect, ScopeCondition

logger = logging.getLogger(__name__)


# ===== 常量定义 =====


DEFAULT_SCOPE_GENERIC_ALL: list[ScopeCondition] = [
    ScopeCondition(scope_type="GENERIC_ALL", value="ALL"),
]
"""照应词无可用antecedent时的fallback scope条件。"""

# 照应词前缀集合——用于排除非实体描述的匹配（§2.6.1）


ANAPHORA_PREFIXES: set[str] = {
    '那些', '那只', '那个', '这张', '这类', '该', '其',
    '这些', '这个', '该怪兽', '该卡',
}

# 照应词完整后缀集合——用于排除匹配到照应词本身的实体描述
# 当 find_recent_countable_entity / _find_nearest_entity_description 匹配的文本
# 以这些已知照应词结尾时，表示匹配到了照应词而非前置实体，应排除。
# 例如 (\d+)张.{0,20}卡 匹配到 "2张以上存在的场合，这张卡" 末端 "这张卡" 是照应词。


ANAPHORA_SUFFIXES: set[str] = {
    '那些怪兽', '那只怪兽', '那个怪兽', '那些卡', '那张卡',
    '那个效果', '这张卡', '这些怪兽', '这些卡',
}


def log_warning(message: str) -> None:
    """记录照应词解析警告。"""
    logger.warning(f"[AnaphoricResolver] {message}")


# ===== P55-FIX-2 新增辅助函数 =====
