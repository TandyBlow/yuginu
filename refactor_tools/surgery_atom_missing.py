"""surgery_atom_missing.py — atom_missing.py 函数手术(阶段1)。

_extract_missing_atoms 单函数 660 行(6-667)超 200, 按 atom 类别注释边界切 4 段:
  group1(32-151):  NEGATIVE_AURA/PASSIVE/SELF_LP_DAMAGE/SELF_BEHAVIOR_RESTRICTION/NORMAL_SUMMON_COST_REDUCTION
  group2(153-328): AURA免疫/ANTI_CHAIN/NEGATE/UNAFFECTED/CANNOT_BE_ATTACK/GY_BANISH_MACRO/TRIBUTE_SUBSTITUTE/CHANGE_BATTLE_POSITION/装备类
  group3(330-502): SET_IN_SLOT/MATERIAL_*/FUSION_SUBSTITUTE/FIELD_ARCHETYPE_LIMIT/MATERIAL_ROLE_FLEX/CHOOSE_ONE/杂项
  group4(504-665): RITUAL_TRIBUTE/META_ACTIVATION/QUICK_EFFECT/FIELD_SPELL_GRANT/ZONE_RELOCATE/META_EFFECT_GRANT/XYZ/MONSTER_ABILITY/BATTLE_DAMAGE_REFLECT/FORCE_ATTACK/SELF_BANISH/ALT_WIN
每段抽为顶层 group 函数(原地 append atoms, 签名 (atoms, text, card, original_text, existing, scopes))。
主函数保留 docstring + existing/scopes 计算 + 4 次 group 调用 + return, 删原函数内 import(搬到 group)。
每 group 函数体开头按 ast 检测补 import re + from model.card import <用到的名字>(textwrap.dedent 后解析)。
段间顺序依赖(any(a.type...) 跨块检查)通过共享同一 atoms list 引用 + 按原顺序调用保持等价。
倒序替换避免索引偏移。等价性由 refactor_equiv.py check 兜底。
"""
import os, ast, textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'atom_missing.py')

GROUPS = [
    ('_extract_atoms_group1', 32, 151),
    ('_extract_atoms_group2', 153, 328),
    ('_extract_atoms_group3', 330, 502),
    ('_extract_atoms_group4', 504, 665),
]
MODEL_CARD_NAMES = ['AtomEffect', 'ScopeCondition', 'CardType', 'MonsterType', 'TargetOwner', 'MetaEffectType']
IMPORT_START, IMPORT_END = 26, 27   # 主函数内 import re / model.card(删, 搬到 group)

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()


def block(s, e):
    return ''.join(lines[s-1:e])


def detect_imports(body_text):
    """dedent 后 ast 解析, 返回 (model.card 名字列表, 是否用 re)。"""
    tree = ast.parse(textwrap.dedent(body_text))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            names.add(node.value.id)
    mc = sorted(n for n in MODEL_CARD_NAMES if n in names)
    return mc, ('re' in names)


# 构造 4 个 group 函数(段代码原样作函数体, 4空格基础缩进不变)
group_funcs = []
for name, s, e in GROUPS:
    body = block(s, e)
    mc, needs_re = detect_imports(body)
    hdr = f"def {name}(atoms, text, card, original_text, existing, scopes):\n"
    imp = ""
    if needs_re:
        imp += "    import re\n"
    if mc:
        imp += f"    from model.card import {', '.join(mc)}\n"
    group_funcs.append(hdr + imp + body + "\n")

# 倒序替换主函数内 4 段为调用(段1从32起, 不影响 26-27 import 位置)
for name, s, e in reversed(GROUPS):
    lines[s-1:e] = [f"    {name}(atoms, text, card, original_text, existing, scopes)\n"]

# 删主函数内 import(行26-27)
lines[IMPORT_START-1:IMPORT_END] = []

# 文件末尾追加 4 group 函数
new_text = ''.join(lines).rstrip() + '\n\n\n' + '\n\n\n'.join(group_funcs) + '\n'

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

print(f"surgery done: {SRC}")
print(f"  new total lines: {new_text.count(chr(10))}")
for (name, s, e), gtxt in zip(GROUPS, group_funcs):
    print(f"  {name}: {gtxt.count(chr(10))} lines")
