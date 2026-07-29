"""enum_doc — 由 sync_check.py 拆出"""

import re
import sys
import os
from collections import defaultdict

SECTION_MAP = {
    # §2.4触发条件分布在多个小节中，通过搜索枚举值表格定位
    "§2.4 触发条件枚举": [
        r'#{2,4}\s+2\.4\.0\.3',        # ON_DESTROYED / ON_SENT_TO_GY / ON_BANISHED owner 细分
        r'#{2,4}\s+2\.4\.1(?!\.)',     # 复合触发条件（CompoundTrigger）
        r'#{2,4}\s+2\.4\.3',            # 双事件OR触发
        r'#{2,4}\s+2\.4\.2',            # 触发条件的附加约束
        # 回退：直接在文档中搜索TriggerCondition相关表格
    ],
    "§2.5 频率限制枚举": [
        r'#{2,4}\s+2\.5\s+频率限制类型枚举',
    ],
    "§3.2.1 原子类型枚举": [
        r'#{2,4}\s+3\.2\.1\s+正收益原子',
        r'#{2,4}\s+3\.2\.1(?!\.)',
        r'#{2,3}\s+3\.2\s+原子类型枚举',
    ],
    "§3.2.2 cost类型枚举": [
        r'#{2,4}\s+3\.2\.2\s+负收益原子',
        r'#{2,4}\s+3\.2\.2(?!\.)',
    ],
    "§3.1 scope条件枚举": [
        r'type:\s*Enum\s*#\s*ARCHETYPE',  # 代码块中的scope类型注释行（优先匹配，在§3.1节的代码块中）
        r'#{2,4}\s+3\.1\.1\s+[Ss]cope',
        r'#{2,4}\s+3\.1\s+[Ss]cope[Cc]ondition',
        r'#{2,4}\s+3\.1\s+原子效果提取',
    ],
    "§5.5 角色类型枚举": [
        r'#{2,4}\s+5\.5\s+战术角色匹配',
        r'#{2,4}\s+5\.5\s+角色类型枚举',
        r'#{2,4}\s+5\.5\s+卡片角色',
        r'#{2,4}\s+5\.5\s+战术角色',
        # 注：§5.5无传统markdown枚举表（角色以段落文本描述），
        # 若匹配到§5.5标题后无枚举表则返回-1，避免跨节误匹配
    ],
}


def _find_section_start(content: str, section_key: str) -> int:
    """在文档中找到对应节名的起始位置
    
    使用SECTION_MAP中的正则模式按优先级匹配，
    找到后返回表格区域起始位置（标题后的第一个表格分隔行"|---"的偏移）
    对§3.1等代码块枚举，返回代码块中 type: Enum 注释行的偏移
    """
    if section_key not in SECTION_MAP:
        # 回退：直接搜索原始节名
        pattern = re.escape(section_key)
        m = re.search(pattern, content)
        return m.end() if m else -1
    
    for pattern in SECTION_MAP[section_key]:
        m = re.search(pattern, content)
        if m:
            # P52-ARCH-5: 检查是否匹配到代码块中的type: Enum注释行
            if 'type:' in pattern and 'Enum' in pattern:
                # 代码块枚举行——返回该行起始位置
                line_start = content.rfind('\n', 0, m.start()) + 1
                return line_start if line_start > 0 else m.start()
            # 从匹配点向后找到第一个表格分隔行 "|---" 或第一个表格数据行
            # 限制搜索范围：对于无表格的§5.5等章节，用较小窗口避免跨节误匹配
            search_limit = 3000 if '战术角色匹配' in pattern or '角色类型枚举' in pattern or '卡片角色' in pattern or '战术角色' in pattern else 15000
            after = content[m.end():m.end() + search_limit]
            # 找到表格区域的起始："|---...---|" 或直接找第一个 "| 枚举值 |" 行
            table_sep = re.search(r'\|[\s\-]+\|', after)
            if table_sep:
                # 表格分隔行之后就是表格数据
                return m.end() + table_sep.end()
            # 回退：找第一个看起来像枚举表行的内容
            table_start = re.search(r'\|\s*([A-Z][A-Z0-9_]+)\s*\|', after)
            if table_start:
                return m.end() + table_start.start()
            return m.end()
    
    return -1


# ===== 文档枚举表提取 =====


def extract_enum_from_doc(doc_path: str, section: str) -> list[tuple[str, str]]:
    """从框架MD文档中提取指定§节的枚举表
    
    返回: [(code_gen_ident, description), ...]
    """
    with open(doc_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 查找对应节
    start = _find_section_start(content, section)
    if start < 0:
        return []
    
    # 从该节开始提取表格行
    section_content = content[start:start + 8000]
    
    # 需要跳过的表头关键词和假阳性
    SKIP_HEADERS = {
        '枚举值', '值', 'code_gen_ident', 'Value',
        '语义类别', '模板ID', '标准措辞模板',
        '现行OCG术语', '来源', '方法', '说明',
        '中文文本模式',
        'ATK', 'DEF', 'ICP', 'SYN', 'EFF', 'ACC', 'VUL',
        'ISD', 'MAT', 'OBB', 'ICP_TOTAL',
        'ON', 'OR', 'AND', 'NOT', 'IF',
        'COST', 'LOCK', 'AUTO',
        'timing_window_multiplier', 'marginal_factor',
        'frequency_multiplier', 'quality_multiplier',
        'base_value', 'quantity', 'scope_type',
        'SPIRIT', 'UNION', 'GEMINI', 'FLIP', 'TOON', 'TUNER',
        'MAIN_MONSTER_ZONE', 'EXTRA_MONSTER_ZONE', 'SAME_COLUMN',
        'LINKED', 'MUTUAL_LINKED', 'EXTRA_LINKED', 'NOT_LINKED',
        'FROM_EXTRA_DECK', 'FROM_HAND', 'FROM_GY', 'FROM_BANISH',
        'FROM_MAIN_DECK', 'RITUAL_SUMMONED',
        'MIDRANGE', 'AGGRO', 'BURN', 'COMBO',
        'ADJACENT_ZONE', 'PENDULUM_ZONE',
    }
    
    entries = []
    
    # P52-ARCH-5: §3.1的scope类型枚举在代码块注释中（非markdown表格）
    code_block_enum = re.search(
        r'type:\s*Enum\s*#\s*([^\n]+)',
        section_content
    )
    if code_block_enum:
        comment_line = code_block_enum.group(1)
        for ident in re.findall(r'([A-Z][A-Z0-9_]{2,})', comment_line):
            if ident and ident not in SKIP_HEADERS:
                entries.append((ident, ''))
        return entries
    
    # 匹配表格行: | ENUM_VALUE | 描述 | ...
    table_pattern = r'\|\s*([A-Z][A-Z0-9_]{2,})\s*\|\s*([^|\n]*?)\s*\|'
    seen = set()
    for m in re.finditer(table_pattern, section_content):
        ident = m.group(1).strip()
        desc = m.group(2).strip()
        if ident and ident not in SKIP_HEADERS and ident not in seen:
            seen.add(ident)
            entries.append((ident, desc))
    
    return entries


# ===== 代码Enum提取 =====
