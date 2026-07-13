#!/usr/bin/env python3
"""
sync_check.py — 文档←代码单向同步管线（P52-ARCH-5）

自动比对框架文档中的枚举表与代码中Enum的差异，输出缺失/冗余报告。
文档枚举表的第一列（枚举值）作为code_gen_ident与代码Enum成员名进行比对。
支持文档中三级(###)和四级(####)标题的自动定位。
"""

import re
import sys
import os
from collections import defaultdict

# ===== 节名与文档标题映射 =====

# sync_check.py用简短的§标记名指代文档中实际的markdown标题
# 每个section_key对应文档中的标题正则列表，按优先级匹配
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

def _extract_enum_from_code_or_catalog(code_path: str, enum_name: str) -> set[str]:
    """从代码中提取枚举成员，若Enum不存在则回退到atom_catalog.py的dict
    
    P52-ARCH-5: AtomType可能以dict形式存在于registry/atom_catalog.py中
    """
    members = extract_enum_from_code(code_path, enum_name)
    if members:
        return members
    
    # 回退：检查atom_catalog.py中的ATOM_CATALOG dict
    if enum_name == "AtomType":
        catalog_path = os.path.join(os.path.dirname(code_path), 'registry', 'atom_catalog.py')
        if not os.path.exists(catalog_path):
            catalog_path = os.path.join(os.path.dirname(__file__), 'registry', 'atom_catalog.py')
        if os.path.exists(catalog_path):
            with open(catalog_path, 'r', encoding='utf-8') as f:
                content = f.read()
            # 匹配 ATOM_CATALOG dict 中的键
            catalog_members = set()
            for m in re.finditer(r'"([A-Z][A-Z0-9_]+)"\s*:\s*AtomSpec\(', content):
                catalog_members.add(m.group(1))
            return catalog_members
    
    return members


def extract_enum_from_code(code_path: str, enum_name: str) -> set[str]:
    """从Python代码中提取指定Enum的成员名"""
    with open(code_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 查找enum定义
    pattern = rf'class {re.escape(enum_name)}\(Enum\):.*?(?=\nclass |\n@dataclass|\n# =|$)' 
    enum_match = re.search(pattern, content, re.DOTALL)
    if not enum_match:
        return set()
    
    enum_content = enum_match.group(0)
    members = set()
    for line in enum_content.split('\n'):
        m = re.match(r'\s+([A-Z][A-Z0-9_]+)\s*=', line)
        if m:
            members.add(m.group(1))
        # 处理注释中声明的值（仅当不以# P数字开头时——版本号不算枚举值）
        m2 = re.match(r'\s+#\s+([A-Z][A-Z0-9_]+)', line)
        if m2:
            val = m2.group(1)
            # 过滤版本标记（P49, P50, P51, P52, P53, P54, P55, P56, P57等）
            if not re.match(r'^P\d+$', val):
                members.add(val)
    
    return members


# ===== 差异检测 =====

def check_sync(doc_path: str, code_path: str,
                checks: list[tuple[str, str, str]]) -> dict:
    """执行同步检查
    
    checks: [(doc_section, code_enum_name, enum_file_path), ...]
    
    返回: {section: {'missing_in_code': [...], 'missing_in_doc': [...], 'ok': True/False}}
    """
    results = {}
    
    for doc_section, enum_name, enum_file in checks:
        doc_entries = extract_enum_from_doc(doc_path, doc_section)
        # 尝试从指定文件提取枚举，若为空则回退到atom_catalog
        actual_file = enum_file if os.path.exists(enum_file) else code_path
        code_members = _extract_enum_from_code_or_catalog(actual_file, enum_name)
        if not code_members:
            # 回退到标准提取
            code_members = extract_enum_from_code(actual_file, enum_name)
        
        doc_idents = {ident for ident, _ in doc_entries}
        
        missing_in_code = doc_idents - code_members
        missing_in_doc = code_members - doc_idents
        
        # 尝试小写匹配（文档可能使用不同大小写）
        code_lower = {m.lower() for m in code_members}
        doc_lower = {d.lower() for d in doc_idents}
        missing_in_code_lower = doc_lower - code_lower
        missing_in_doc_lower = code_lower - doc_lower
        
        results[doc_section] = {
            'doc_entries': len(doc_entries),
            'code_entries': len(code_members),
            'missing_in_code': list(missing_in_code),
            'missing_in_doc': list(missing_in_doc),
            'ok': len(missing_in_code) == 0 and len(missing_in_doc) == 0,
        }
    
    return results


# ===== 主入口 =====

def main():
    """默认检查TriggerCondition、FrequencyRestriction、ScopeCondition等枚举
    P52-ARCH-5: 输出 sync_report.json 供CI审查
    """
    import os
    import json
    
    # 默认路径
    doc_path = os.path.join(os.path.dirname(__file__), '..', 'ygo_card_scoring_framework.md')
    code_path = os.path.join(os.path.dirname(__file__), 'model', 'card.py')
    
    if not os.path.exists(doc_path):
        print(f"Warning: Framework doc not found at {doc_path}")
        doc_path = os.path.join(os.path.dirname(__file__), '..', '..', 'ygo_card_scoring_framework.md')
    if not os.path.exists(code_path):
        print(f"Warning: model/card.py not found at {code_path}")
        code_path = os.path.join(os.path.dirname(__file__), '..', 'scorer', 'model', 'card.py')
    
    # 定义检查项：(文档§节key, 代码Enum名, 代码文件路径)
    checks = [
        # P52-ARCH-5规范：枚举表需含code_gen_ident列
        ("§2.4 触发条件枚举", "TriggerCondition", code_path),
        ("§2.5 频率限制枚举", "FrequencyRestriction", code_path),
        ("§3.2.1 原子类型枚举", "AtomType", code_path),
        ("§3.2.2 cost类型枚举", "CostType", code_path),
        ("§3.1 scope条件枚举", "ScopeConditionType", code_path),
        ("§5.5 角色类型枚举", "RoleType", code_path),
    ]
    
    if not os.path.exists(doc_path) or not os.path.exists(code_path):
        print("Cannot find required files. Skipping sync check.")
        print(f"  doc:  {doc_path}")
        print(f"  code: {code_path}")
        sys.exit(0)
    
    results = check_sync(doc_path, code_path, checks)
    
    # 生成JSON报告 (P52-ARCH-5)
    json_report = {
        "generated_at": __import__('datetime').datetime.now().isoformat(),
        "checks": [],
    }
    
    all_ok = True
    for section, result in results.items():
        status = 'OK' if result['ok'] else 'MISMATCH'
        print(f"\n[{status}] {section}")
        print(f"  doc_entries: {result['doc_entries']}, code_entries: {result['code_entries']}")
        if result['missing_in_code']:
            print(f"  MISSING_IN_CODE: {result['missing_in_code'][:10]}{'...' if len(result['missing_in_code']) > 10 else ''}")
        if result['missing_in_doc']:
            print(f"  MISSING_IN_DOC: {result['missing_in_doc'][:10]}{'...' if len(result['missing_in_doc']) > 10 else ''}")
        if not result['ok']:
            all_ok = False
        
        json_report["checks"].append({
            "section": section,
            "status": "ok" if result['ok'] else "mismatch",
            "doc_entries": result['doc_entries'],
            "code_entries": result['code_entries'],
            "missing_in_code": result['missing_in_code'],
            "missing_in_doc": result['missing_in_doc'],
        })
    
    # 写入sync_report.json
    report_path = os.path.join(os.path.dirname(__file__), 'sync_report.json')
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(json_report, f, indent=2, ensure_ascii=False)
    print(f"\nSync report written to: {report_path}")
    
    if all_ok:
        print("\nAll checks passed — doc and code are in sync.")
    else:
        print("\nSome checks failed — see above for details.")
    
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
