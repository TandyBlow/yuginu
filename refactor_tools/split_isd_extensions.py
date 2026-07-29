#!/usr/bin/env python3
"""split_isd_extensions.py — 把 scoring/isd_extensions.py 逐字切成 isd_extensions/ 包。

纯结构搬运: 从源文件按顶层块(def / 模块级赋值)切片, 整块逐字移到目标子模块,
每个子模块 <200 行, __init__.py 重导出全部公开名, 导入路径不变。
等价性由 refactor_equiv.py 兜底。
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 项目根
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'isd_extensions.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'isd_extensions')

BASE_IMPORTS = (
    "from utils import clamp\n"
    "from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect, TargetOwner\n"
    "import re\n"
)

# module -> (members 按出现顺序, [sibling import 行])
MODULES = {
    'tribute_helpers': (
        ['calculate_tribute_feasibility', 'extract_banish_alternative_condition', 'count_qualifying_monsters_in_GY'],
        []),
    'tribute': (
        ['tribute_accessibility', 'tribute_accessibility_by_atk_def', 'tribute_accessibility_dual_channel'],
        ['from .tribute_helpers import calculate_tribute_feasibility, extract_banish_alternative_condition, count_qualifying_monsters_in_GY']),
    'ritual': (
        ['ritual_spell_accessibility', 'ritual_isd_adjustment', 'ritual_source_restriction_multiplier'],
        ['from .tribute import tribute_accessibility_dual_channel']),
    'dual_state': (
        ['extract_token_level', 'extract_token_count', 'token_closed_loop_bonus',
         'gemini_dual_state_isd', 'union_equip_state_vul', 'trap_monster_dual_type_icp'],
        []),
    'toon': (
        ['toon_isd_multiplier', 'toon_isd_adjustment', 'toon_obb_bonus'],
        []),
    'xyz_change': (
        ['_XYZ_CHANGE_PATTERNS', '_has_xyz_change_path', 'apply_use_restriction_with_xyz_change_exemption',
         'xyz_change_path_isd', 'xyz_change_path_bonus', 'counter_atk_estimate', 'xyz_overlay_alternative_isd'],
        []),
    'synchro_demand': (
        ['find_synchro_combinations', '_cost_scope_matches_card', 'demand_driven_accessibility_bonus'],
        []),
    'grave': (
        ['grave_vulnerability_bonus', 'banished_multi_step_isd'],
        []),
    'summon_cost': (
        ['summon_rule_cost_feasibility', 'summon_rule_cost_ease'],
        []),
    'named_req': (
        ['named_card_requirement_isd_penalty'],
        []),
    'event_stats': (
        ['poisson_cdf', '_count_event_producers_in_D', '_P_EVENT_MAP_SPEC'],
        []),
    'conditional_isd': (
        ['calculate_conditional_ISD'],
        ['from .event_stats import poisson_cdf']),
    'event_driven': (
        ['event_driven_isd'],
        ['from .event_stats import _count_event_producers_in_D, _P_EVENT_MAP_SPEC']),
    'gy_path': (
        ['_card_has_protection_from', '_count_cards_that_can_send_to_gy',
         'calculate_gy_path_reachability', 'two_stage_gy_banish_isd'],
        []),
    'summon_method': (
        ['calculate_summon_method_availability'],
        []),
    'material': (
        ['calculate_material_reachability', 'calculate_material_reachability_normalized', 'calculate_material_availability'],
        ['from .summon_method import calculate_summon_method_availability']),
    'eda_helpers': (
        ['_eda_scope_matches', '_calculate_extra_deck_eda'],
        []),
    'pendulum': (
        ['calculate_pendulum_summon_availability', '_calculate_pendulum_eda'],
        ['from .eda_helpers import _eda_scope_matches']),
    'extra_deck': (
        ['calculate_extra_deck_accessibility'],
        ['from .eda_helpers import _eda_scope_matches, _calculate_extra_deck_eda',
         'from .pendulum import _calculate_pendulum_eda']),
}


def parse_blocks(text):
    """返回 {member_name: block_text}, 按列0的 def / 赋值 切顶层块。"""
    lines = text.splitlines(keepends=True)
    starts = []
    for i, ln in enumerate(lines):
        m = re.match(r'def (\w+)\s*\(', ln)
        if m:
            starts.append((i, m.group(1)))
            continue
        m = re.match(r'([A-Za-z_]\w*)\s*[:=]', ln)
        if m and not ln.startswith(('import ', 'from ')):
            starts.append((i, m.group(1)))
    blocks = {}
    for idx, (start, name) in enumerate(starts):
        end = starts[idx + 1][0] if idx + 1 < len(starts) else len(lines)
        blocks[name] = ''.join(lines[start:end])
    return blocks


def main():
    with open(SRC, encoding='utf-8') as f:
        text = f.read()
    blocks = parse_blocks(text)

    # 校验: 每个 config 成员都能在源文件找到
    all_members = [m for members, _ in MODULES.values() for m in members]
    missing = [m for m in all_members if m not in blocks]
    if missing:
        raise SystemExit(f"FATAL: config 里的成员在源文件找不到: {missing}")
    extra = [m for m in blocks if m not in all_members]
    if extra:
        print(f"WARN: 源文件有顶层块未分配到任何模块(将丢失!): {extra}")
        raise SystemExit(f"FATAL: 未分配的顶层块: {extra}")

    os.makedirs(PKG, exist_ok=True)
    public_by_module = {}
    for modname, (members, siblings) in MODULES.items():
        header = f'"""isd_extensions.{modname} — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""\n\n'
        sib = ('\n'.join(siblings) + '\n\n') if siblings else ''
        body = '\n\n'.join(blocks[m].rstrip() + '\n' for m in members)
        content = header + BASE_IMPORTS + '\n' + sib + body
        path = os.path.join(PKG, modname + '.py')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        public_by_module[modname] = [m for m in members if not m.startswith('_')]
        nlines = content.count('\n') + (0 if content.endswith('\n') else 1)
        flag = '  <<< OVER 200' if nlines > 200 else ''
        print(f"  {modname}.py: {nlines} lines{flag}")

    # __init__.py: 重导出全部公开名
    init_lines = ['"""isd_extensions — ISD扩展包(由 isd_extensions.py 拆分而来)。公开面保持不变。"""\n\n']
    for modname, members in public_by_module.items():
        if not members:
            continue
        joined = ', '.join(members)
        init_lines.append(f'from .{modname} import {joined}\n')
    with open(os.path.join(PKG, '__init__.py'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(init_lines) + '\n')
    n_public = sum(len(v) for v in public_by_module.values())
    print(f"  __init__.py: re-exports {n_public} public names from {len(MODULES)} modules")

    os.remove(SRC)
    print(f"\nDONE: removed {SRC}, created package {PKG}")


if __name__ == '__main__':
    main()
