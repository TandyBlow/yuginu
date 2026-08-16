"""enum_doc — 由 sync_check.py 拆出"""

import re
import sys
import os
from collections import defaultdict

# 每节枚举的顶层锚点 + 标题级别 + 节号前缀（用于节边界扫描）。
# 锚点 = 该维度枚举的顶层节标题；end = 下一个同级别/更浅标题（排除子节如 2.4.1 之于 2.4，
# 排除代码围栏内 `# 注释` 假标题），从而保证整节被扫描，修复原 8000 字符窗口对长节漏扫的问题。
# key 与 check_cli.py 的 checks 中 doc_section 对应。
ANCHORS = {
    "§2.4 触发条件枚举":   (r'^#{2,4}\s+2\.4\s',   3, "2.4"),
    "§2.5 频率限制枚举":   (r'^#{2,4}\s+2\.5\s',   3, "2.5"),
    "§3.1 scope条件枚举":  (r'^#{2,4}\s+3\.1\s',   3, "3.1"),
    "§3.2.1 原子类型枚举": (r'^#{2,4}\s+3\.2\.1\s', 4, "3.2.1"),
    "§3.2.2 cost类型枚举": (r'^#{2,4}\s+3\.2\.2\s', 4, "3.2.2"),
    "§5.5 角色类型枚举":   (r'^#{2,4}\s+5\.5\s',   3, "5.5"),
}

# 代码围栏行（``` 或 ~~~）
_FENCE_RE = re.compile(r'^[ \t]{0,3}(`{3,}|~{3,})[^\n]*$', re.M)


def _section_range(content: str, section_key: str):
    """返回 (start, end) 节内容区间（不含节标题行）。

    - 锚点：ANCHORS[section_key] 的顶层节标题（如 `### 2.4 触发条件`）。
    - end：下一个标题级别 <= 锚点级别、且非本节子节（编号不以 anchor_num. 开头）、
      且不在代码围栏内的标题行；找不到则到文件尾。
    - 找不到锚点返回 None。
    """
    if section_key not in ANCHORS:
        return None
    anchor_re, level, anchor_num = ANCHORS[section_key]
    m = re.search(anchor_re, content, re.M)
    if not m:
        return None
    start = m.end()
    tail = content[start:]
    fence_offsets = [fm.start() for fm in _FENCE_RE.finditer(tail)]
    for hm in re.finditer(r'^#{1,6}\s', tail, re.M):
        off = hm.start()
        # 代码围栏内（奇数次围栏标记前）的 `# 注释` 行不是标题
        if sum(1 for fo in fence_offsets if fo < off) % 2 == 1:
            continue
        hl = len(hm.group(0).strip())
        if hl > level:
            continue
        line_end = tail.find('\n', off)
        line = tail[off:line_end if line_end != -1 else len(tail)]
        num_m = re.match(r'^#{1,6}\s+(\d+(?:\.\d+)*)', line)
        if num_m and num_m.group(1).startswith(anchor_num + '.'):
            continue  # 子节（如 2.4.1 之于 2.4）
        return start, start + off
    return start, len(content)


# ===== 文档枚举表提取 =====


def extract_enum_from_doc(doc_path: str, section: str) -> list[tuple[str, str]]:
    """从框架MD文档中提取指定§节的枚举表

    返回: [(code_gen_ident, description), ...]
    """
    with open(doc_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 顶层锚点定位 + 节边界扫描（整节），替代原 8000 字符窗口
    rng = _section_range(content, section)
    if rng is None:
        return []
    start, end = rng
    section_content = content[start:end]
    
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
        # 值表内的非目标枚举假阳性（§3.2.1 NEGATE 子类型行、§3.2.2 RIDER 修饰器行）
        # 2026-08-16: NEGATE_EFFECT 已是真实原子类型（康），从跳过集移除
        'NEGATE_FROM_BANISH', 'NEGATE_FROM_FIELD', 'NEGATE_FROM_GY', 'NEGATE_FROM_HAND',
        'NEGATE_ACTIVATION_VALUE',
        'SELF_DESTROY', 'DAMAGE_TO_SELF',
        'RIDER_BANISH_ON_LEAVE', 'RIDER_DESTROY_ON_LEAVE', 'RIDER_NEGATE_EFFECTS_AFTER',
        'RIDER_NO_TRIBUTE', 'RIDER_RETURN_TO_HAND_ON_LEAVE', 'RIDER_DESTROY_END_PHASE',
        'RIDER_NO_MATERIAL', 'RIDER_IGNORE_SUMMON_COND',
    }

    # 每节专属跳过集：同一 ident 可能是另一枚举的合法成员（如 RIDER_CANNOT_ATTACK 是 AtomType
    # 成员、也出现在 §3.2.2 散文里），全局 SKIP_HEADERS 无法区分，故按节覆盖。
    SECTION_SKIP = {
        # §2.4 除 TriggerCondition 外还含 TriggerConstraint / CompoundTrigger 枚举成员
        "§2.4 触发条件枚举": {
            'SELF_IN_BANISH', 'NOT_SELF_ACTIVATED', 'ON_SELF_SUMMONED_OR_SS', 'OWN_TURN',
            'OPPONENT_TURN', 'OPPONENT_SS_EXACTLY_ONE', 'OPPONENT_MONSTER_EFFECT_ACTIVATION',
            'BATTLE_OPPONENT_ATK_RANGE', 'SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT',
            'SELF_IN_GY', 'ON_SELF_SUMMONED', 'AFTER_CHAIN_LINK',
            'OPPONENT_MONSTER_IS_SPECIAL_SUMMONED', 'PENDULUM_PLACEMENT', 'SELF_LP_LOWER',
            'OPPONENT_SPELL_ACTIVATION', 'ON_SELF_SUMMONED_OR_FLIPPED', 'SUMMON_TYPE_FILTER',
            'FIELD_HAS_SPECIFIC_CARD', 'SELF_MONSTER_IN_BATTLE', 'OPPONENT_TRAP_ACTIVATION',
            'FIELD_CONDITION', 'EXCLUDES_SELF_AS_PARTICIPANT',
            'ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS',
        },
        # §3.2.2 散文里的非 CostType 词（RIDER_CANNOT_ATTACK 是 AtomType 合法成员，故按节跳过）
        "§3.2.2 cost类型枚举": {
            'SPECIAL_SUMMON', 'RIDER_SHUFFLE_TO_DECK_ON_LEAVE', 'RIDER_CONDITIONAL_LEAVE_MODIFY',
            'SELF_SPIN', 'SELF_BANISH', 'SELF_BOUNCE', 'RIDER_CANNOT_ATTACK',
        },
        # §5.5 散文里的 CONTROL 是 ScopeConditionType 成员，非 RoleType
        "§5.5 角色类型枚举": {'CONTROL'},
    }

    entries = []
    
    # P52-ARCH-5: 仅 §3.1 scope 类型枚举在代码块注释中（非markdown表格）。
    # 其他节若也出现 `type: Enum #`（如 §2.4.2 TriggerConstraint 代码块）会劫持提取，
    # 因此 code_block_enum 路径仅对 §3.1 生效。
    if section == "§3.1 scope条件枚举":
        code_block_enum = re.search(
            r'type:\s*Enum\s*#\s*([^\n]+)',
            section_content
        )
        if code_block_enum:
            # 注释行只承载 scope 类型枚举 idents（空格分隔），
            # 不再过 SKIP_HEADERS——该集合含 scope 值 token（SAME_COLUMN/ADJACENT_ZONE 等），
            # 会误过滤真实类型成员。
            comment_line = code_block_enum.group(1)
            for ident in re.findall(r'([A-Z][A-Z0-9_]{2,})', comment_line):
                if ident:
                    entries.append((ident, ''))
            return entries
    
    # 匹配表格行: | ENUM_VALUE | 描述 | ...
    table_pattern = r'\|\s*([A-Z][A-Z0-9_]{2,})\s*\|\s*([^|\n]*?)\s*\|'
    seen = set()
    section_skip = SECTION_SKIP.get(section, ())
    for m in re.finditer(table_pattern, section_content):
        ident = m.group(1).strip()
        desc = m.group(2).strip()
        if ident and ident not in SKIP_HEADERS and ident not in section_skip and ident not in seen:
            seen.add(ident)
            entries.append((ident, desc))

    return entries


# ===== 代码Enum提取 =====
