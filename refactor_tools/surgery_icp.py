"""surgery_icp.py — scorer/scoring/icp.py 的 calculate_effect_icp 函数手术(阶段1)。

calculate_effect_icp 单函数 496 行(超 §5 的 200 行上限), 抽 6 个私有 helper,
每个 <200 行, 零行为变更。技法 = 行号切片 + 倒序替换 + 逐字搬运(共享变量当参数传)。

缩进剥离用 dedent_n(text, n): 对每条非空行去首位恰好 n 空格(空行保留),
不对 textwrap.dedent 的"公共最小缩进"赌运气——if/else 体内 8/12/16 混缩进,
dedent 会把 8 缩进注释顶到列 0 导致 return outside function。

local 耦合: mults(tuple) immutable 跨块传; total/max_atom_value 用返回值接管。
BLOCK4 的 atom.timing_window_multiplier 就地变异留在 helper A 内。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'icp.py')

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()  # lines[i] = 行(i+1)


def block(s, e):
    return ''.join(lines[s - 1:e])


def dedent_n(text, n):
    """每条非空行去首位恰好 n 空格; 纯空白行保留为空。"""
    out = []
    for ln in text.splitlines(keepends=True):
        if ln.strip() == '':
            out.append('\n')
            continue
        if ln.startswith(' ' * n):
            out.append(ln[n:])
        else:
            out.append(ln)  # 本就不满 n, 原样(防错)
    return ''.join(out)


# ===== helper A: _compute_effect_multipliers (L529-707) =====
#   prelude, 函数体内 4 缩进起步(L604 等深内为 8)。 去 4 空格 → 函数体。
A_BODY = block(529, 707)   # 已是函数体内 4 缩进, 不 dedent, 直作新函数体
helper_a = (
    "def _compute_effect_multipliers(effect, card):\n"
    + A_BODY
    + "    return (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,\n"
    "            self_select_discount, opponent_self_select)\n\n\n"
)

# ===== helper B: _accumulate_conditional_group_icp (L712-775) =====
#   `if effect.conditional_groups:` 体(8 缩进)。剥 if 行 + 去 4(8→4 留函数体内)。
B_RAW = block(712, 775)
_b_if, B_BODY = B_RAW.split('\n', 1)
B_BODY = B_BODY + '\n'
B_BODY = dedent_n(B_BODY, 4)   # 8 缩进 if 体 → 4 缩进函数体
B_BODY = B_BODY.replace('total += group_icp * prob', '_gi_total += group_icp * prob')
helper_b = (
    "def _accumulate_conditional_group_icp(effect, card, mults):\n"
    "    freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult, self_select_discount, opponent_self_select = mults\n"
    "    _gi_total = 0.0\n"
    + B_BODY
    + "    return _gi_total\n\n\n"
)

# ===== helper C: _accumulate_atoms_icp (L776 `else:` + L777-924) =====
#   else 体(8 缩进)。剥 else + 去 4。返回 (total_atoms, max_atom_value)。
C_RAW = block(776, 924)
_c_else, C_BODY = C_RAW.split('\n', 1)
C_BODY = C_BODY + '\n'
C_BODY = dedent_n(C_BODY, 4)   # 8 → 4
C_BODY = C_BODY.replace('total += atom_value', '_atoms_total += atom_value')
helper_c = (
    "def _accumulate_atoms_icp(effect, card, deck, mults):\n"
    "    freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult, self_select_discount, opponent_self_select = mults\n"
    "    _atoms_total = 0.0\n"
    "    max_atom_value = 0.0\n"
    + C_BODY           # 体首自带 `for atom in effect.atoms:` (原 L777)
    + "    return _atoms_total, max_atom_value\n\n\n"
)

# ===== helper D: _accumulate_conditional_amplification_icp (L940-960) =====
#   `if effect.conditional_amplification is not None:` 体(8 缩进)。剥 if + 去 4。
D_RAW = block(940, 960)
_d_if, D_BODY = D_RAW.split('\n', 1)
D_BODY = D_BODY + '\n'
D_BODY = dedent_n(D_BODY, 4)
D_BODY = D_BODY.replace('total += a_value', '_amp_total += a_value')
helper_d = (
    "def _accumulate_conditional_amplification_icp(effect, card, mults):\n"
    "    if effect.conditional_amplification is None:  # 原守卫 `if ... is not None` 提进函数\n"
    "        return 0.0\n"
    "    freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult = mults[:5]\n"
    "    _amp_total = 0.0\n"
    + D_BODY
    + "    return _amp_total\n\n\n"
)

# ===== helper E: _accumulate_costs_icp (L962-968) =====
#   顶层 for(4 缩进), 无外层包裹, 原样。
E_BODY = block(962, 968).replace('total += cost_penalty', '_cost_total += cost_penalty')
helper_e = (
    "def _accumulate_costs_icp(effect, card, timing_mult, freq_mult):\n"
    "    _cost_total = 0.0\n"
    + E_BODY
    + "    return _cost_total\n\n\n"
)

# ===== helper F: _apply_effect_level_finalizers (L970-1019) =====
#   顶层(4 缩进), 接 (effect, card, total), 体零改写, 末 `return total` 保留。
F_BODY = block(970, 1019)   # 末含 `    return total\n`
helper_f = (
    "def _apply_effect_level_finalizers(effect, card, total):\n"
    + F_BODY
    + "\n\n\n"
)

# ===== orchestrator: 替换 L528-1019 (原 body 含 return total) 为新 body =====
#   L526 def + L527 docstring 保留。CHOOSE_ONE (L926-936) 用逐字 inline 块, 零改写。
#   A 范围 529-707 已含 `total = 0.0`? 否: L528 `total = 0.0` 不在 A。NEW_BODY 自带。
CHOOSE_INLINE = block(926, 936)   # 11 行, 4 缩进, 逐字

NEW_BODY = (
    "    total = 0.0\n"
    "    (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,\n"
    "     self_select_discount, opponent_self_select) = _compute_effect_multipliers(effect, card)\n"
    "    max_atom_value = 0.0\n"
    "    if effect.conditional_groups:\n"
    "        total += _accumulate_conditional_group_icp(\n"
    "            effect, card, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,\n"
    "                           self_select_discount, opponent_self_select))\n"
    "    else:\n"
    "        _atoms_total, max_atom_value = _accumulate_atoms_icp(\n"
    "            effect, card, deck, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,\n"
    "                                 self_select_discount, opponent_self_select))\n"
    "        total += _atoms_total\n"
    + CHOOSE_INLINE +
    "    total += _accumulate_conditional_amplification_icp(\n"
    "        effect, card, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult))\n"
    "    total += _accumulate_costs_icp(effect, card, timing_mult, freq_mult)\n"
    "    return _apply_effect_level_finalizers(effect, card, total)\n"
)

new_body_lines = NEW_BODY.splitlines(keepends=True)
lines[527:1019] = new_body_lines   # 0-index: L528..L1019

tail = (''.join(lines).rstrip() + '\n\n\n'
        + helper_a + helper_b + helper_c + helper_d + helper_e + helper_f)

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(tail)

print(f"surgery done: {SRC}")
print(f"  orchestrator body: {len(new_body_lines)} lines")
print(f"  appended 6 helpers: A/B/C/D/E/F")
print(f"  new total lines: {tail.count(chr(10))}")