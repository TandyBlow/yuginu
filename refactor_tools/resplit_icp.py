"""resplit_icp.py — 对 icp/ 包内超 200 行子模块做二次拆分。

slicer 的 write_package 只能单文件→包, 不能包内再切。本脚本手动搬函数:
  读源模块, 按函数名切块, 搬到新模块, 从源删, 复制 header/BASE/siblings,
  更新 __init__.py 的 re-export 源, 更新其他模块对该函数的 import 路径。
每次搬完跑 refactor_equiv.py check 验证零 drift。
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'icp')

BASE = (
    "import re\n"
    "from dataclasses import dataclass\n"
    "from typing import Dict, List, Optional, Set, Tuple\n\n"
    "from model.card import (\n"
    "    Card, CardType, MonsterType, Effect, TriggerCondition, TimingWord,\n"
    "    AtomEffect, CostAtom, FrequencyRestriction, ActivationSource,\n"
    "    ThresholdConvergeInfo,\n"
    "    ScopeCondition, MetaEffectType, Rider, BattlePosition, ThresholdSource, TargetOwner,\n"
    "    TargetType, RoleType,\n"
    "    NamedCardDependencyProfile,\n"
    ")\n"
    "from probability_tables import (\n"
    "    TIMING_WORD, SPELL_SPEED, SOURCE_LOCATION, QUALITY, TIMING_WINDOW,\n"
    "    FREQUENCY, PROACTIVE_TRIGGERS, DEFAULT_PROACTIVE_CORRECTION,\n"
    "    ATOM_BASE_VALUES, AND_COMPACT_PENALTY, TRIGGER_CONSTRAINT,\n"
    "    ICP_SCALE_FACTOR, ATK_NORM, DEF_NORM, LEVEL_NORMALIZATION,\n"
    "    STAT_EXPECT, EXPECTED_STATS_BY_LEVEL, SELF_LOCK_PENALTIES, DURATION_MODIFIERS, TIMING_MODIFIERS,\n"
    "    FIELD_STATE_CONSTRAINT_PENALTIES,\n"
    ")\n"
    "from utils import clamp, lookup_norm\n\n"
)


def parse_top_blocks(text):
    """返回 {name: (start_line_idx, end_line_idx, text)} 顶层 def/class/赋值块。"""
    lines = text.splitlines(keepends=True)
    inside = []
    cnt = 0
    for ln in lines:
        inside.append(cnt % 2 == 1)
        cnt += ln.count('"""') + ln.count("'''")
    raw = []
    for i, ln in enumerate(lines):
        if inside[i]:
            continue
        m = re.match(r'def (\w+)\s*\(', ln)
        if m:
            raw.append((i, m.group(1)))
            continue
        m = re.match(r'class (\w+)\b', ln)
        if m:
            raw.append((i, m.group(1)))
            continue
        m = re.match(r'([A-Za-z_]\w*)\s*[:=]', ln)
        if m and not ln.startswith(('import ', 'from ')):
            raw.append((i, m.group(1)))
    starts = []
    for i, name in raw:
        start = i
        while start - 1 >= 0 and lines[start - 1].startswith('@'):
            start -= 1
        starts.append((start, name))
    blocks = {}
    for idx, (start, name) in enumerate(starts):
        end = starts[idx + 1][0] if idx + 1 < len(starts) else len(lines)
        blocks[name] = (start, end, ''.join(lines[start:end]))
    return blocks, lines


def split_module(src_mod, move_to_new, new_mod, new_siblings=()):
    """把 src_mod 中 move_to_new 列出的函数搬到 new_mod。
    src_mod 保留其余。new_mod 用 BASE + new_siblings + 搬来的块。
    返回 (src_new_text, new_text)。"""
    path = os.path.join(PKG, src_mod + '.py')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    blocks, lines = parse_top_blocks(text)
    # 分离 header(到第一个顶层块之前) 与 body
    first_start = min(s for s, _, _ in blocks.values()) if blocks else len(lines)
    header = ''.join(lines[:first_start])
    moved = []
    kept = []
    for name, (s, e, blk) in blocks.items():
        if name in move_to_new:
            moved.append((name, blk))
        else:
            kept.append((name, blk))
    # src 新体: header(去掉指向搬走函数的 sibling import) + 保留块
    src_body = '\n\n'.join(b.rstrip() + '\n' for _, b in kept)
    src_new = header.rstrip() + '\n\n\n' + src_body
    # new 模块
    sib = ('\n'.join(new_siblings) + '\n\n') if new_siblings else ''
    new_body = '\n\n'.join(b.rstrip() + '\n' for _, b in moved)
    new_text = (f'"""{new_mod} — 由 {src_mod}.py 二次拆出"""\n\n' + BASE + '\n' + sib + new_body)
    return src_new, new_text


if __name__ == '__main__':
    # ===== 1. _frequency.py (372) → _frequency.py + _frequency_helpers.py + _cost_as_effect_detect.py =====
    # _frequency 保留: _aggregate_frequency, aggregate_frequency_multiplier
    # _frequency_helpers: calculate_resource_bound, has_ss_self_atom, is_grave_recovery_effect, check_physical_one_time
    # _cost_as_effect_detect: _detect_cost_as_effect

    # step 1a: 从 _frequency 搬 4 个小函数到 _frequency_helpers
    src_new, new_text = split_module(
        '_frequency',
        ['calculate_resource_bound', 'has_ss_self_atom', 'is_grave_recovery_effect', 'check_physical_one_time'],
        '_frequency_helpers')
    with open(os.path.join(PKG, '_frequency.py'), 'w', encoding='utf-8') as f:
        f.write(src_new)
    with open(os.path.join(PKG, '_frequency_helpers.py'), 'w', encoding='utf-8') as f:
        f.write(new_text)
    print(f"_frequency.py -> kept _aggregate_frequency/aggregate_frequency_multiplier; new _frequency_helpers.py")

    # step 1b: 从 _frequency 搬 _detect_cost_as_effect 到 _cost_as_effect_detect
    src_new, new_text = split_module(
        '_frequency',
        ['_detect_cost_as_effect'],
        '_cost_as_effect_detect',
        new_siblings=['from ._constants import _COST_EVENT_TO_COMMON_TRIGGERS'])
    with open(os.path.join(PKG, '_frequency.py'), 'w', encoding='utf-8') as f:
        f.write(src_new)
    with open(os.path.join(PKG, '_cost_as_effect_detect.py'), 'w', encoding='utf-8') as f:
        f.write(new_text)
    print(f"_frequency.py -> moved _detect_cost_as_effect to _cost_as_effect_detect.py")
    print("done step 1")