"""surgery_text_parser.py — 手术 _extract_material_requirement + _strip_preamble。

_extract_material_requirement (754行): 抽 6 helper, 每种素材类型一个。
  每段原样保持 4-space indent (函数体), 只加 def header。
  主函数变薄调度器: 遍历 helpers, 返回首个非 None。

_strip_preamble (290行): 抽 patterns 列表到模块级常量 _PREAMBLE_PATTERNS。
  patterns 从 4-indent 变为 0-indent (模块级)。

倒序替换避免索引偏移。等价性由 refactor_equiv.py 兜底。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'text_parser.py')

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()

def block(s, e):
    """Return lines[s-1:e-1] as string (1-indexed, e exclusive)."""
    return ''.join(lines[s-1:e-1])

# ============================================================
# 1. _extract_material_requirement 手术 (L1337-L2086)
#    6 个独立的 pattern-matching 段 → 6 个 helper 函数
#    每段保持原 4-space indent (函数体), 只加 0-indent def header.
# ============================================================

MATERIAL_SECTIONS = [
    # (helper_name, start_line, end_line_exclusive)
    ('_extract_material_xyz', 1351, 1438),           # 1a+1b: XYZ
    ('_extract_material_link', 1440, 1578),           # 2: Link 主模式
    ('_extract_material_link_variants', 1580, 1687),  # 2b+2c+2d: Link 变体
    ('_extract_material_synchro', 1688, 1873),        # 3+3b: 同调
    ('_extract_material_fusion', 1874, 2014),         # 4+5+6: 融合
    ('_extract_material_other', 2016, 2086),          # 7+8: 召唤起源+等级合计
]

material_helpers_text = []
for name, s, e in MATERIAL_SECTIONS:
    body = block(s, e)
    # Keep original 4-space indent — it becomes the function body indent
    material_helpers_text.append(f"\ndef _{name}(text: str):\n{body}".rstrip() + '\n')

# Build orchestrator body (4-space indent, replaces sections inside function)
orch = ['    # --- material extraction dispatcher (surgery) ---\n']
orch.append('    for _helper in [\n')
for name, _, _ in MATERIAL_SECTIONS[:-1]:
    orch.append(f'        _{name},\n')
orch.append(f'        _{MATERIAL_SECTIONS[-1][0]},\n')
orch.append('    ]:\n')
orch.append('        _req = _helper(text)\n')
orch.append('        if _req is not None:\n')
orch.append('            return _req\n')
orch.append('    return None\n')

# Replace all 6 sections with the orchestrator (reverse order)
for name, s, e in reversed(MATERIAL_SECTIONS):
    lines[s-1:e-1] = orch

# ============================================================
# 2. _strip_preamble (L1047-L1333): 抽 patterns 列表
# ============================================================

# Find exact range of patterns = [...] list
pat_start = None
pat_end = None
for i in range(1046, 1334):  # 0-indexed
    if pat_start is None and 'patterns = [' in lines[i]:
        pat_start = i
    if pat_start is not None and lines[i].strip() == ']':
        pat_end = i + 1
        break

if pat_start is None or pat_end is None:
    raise SystemExit("FATAL: cannot find patterns = [...]")

# Extract patterns block (4-space indent → dedent to 0 for module-level)
pat_body = ''.join(lines[pat_start:pat_end])
# Remove 4-space indent from each line
dedented_pat_lines = []
for ln in pat_body.split('\n'):
    if ln.startswith('    '):
        dedented_pat_lines.append(ln[4:])
    elif ln.strip() == '':
        dedented_pat_lines.append('')
    else:
        dedented_pat_lines.append(ln)
pat_const = '\n'.join(dedented_pat_lines)
# Fix variable name
pat_const = pat_const.replace('patterns = [', '_PREAMBLE_PATTERNS = [', 1)

# Remove patterns block from function body
for i in range(pat_start, pat_end):
    lines[i] = ''

# Update reference from "for pat in patterns:" → "for pat in _PREAMBLE_PATTERNS:"
for i, ln in enumerate(lines):
    if 'for pat in patterns:' in ln:
        lines[i] = ln.replace('patterns:', '_PREAMBLE_PATTERNS:')
        break
else:
    raise SystemExit("FATAL: cannot find 'for pat in patterns:'")

# Clean up empty lines from patterns removal (keep at most 1 blank line consecutively)
cleaned = []
prev_empty = False
for ln in lines:
    is_empty = (ln.strip() == '' or ln == '')
    if is_empty and prev_empty:
        continue
    cleaned.append(ln)
    prev_empty = is_empty
lines = cleaned

# ============================================================
# 3. Assemble
# ============================================================

tail = '\n\n# === surgery extraction: material helpers ===\n'
tail += '\n'.join(material_helpers_text)
tail += '\n# === surgery extraction: preamble patterns ===\n'
tail += pat_const + '\n'

new_text = ''.join(lines).rstrip() + tail

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

nlines = new_text.count('\n')
print(f"surgery done: {SRC}")
print(f"  new total lines: {nlines}")
for name, s, e in MATERIAL_SECTIONS:
    hlp = f"_{name}"
    # Count lines in the helper
    helper_start = new_text.find(f"def {hlp}")
    helper_text = new_text[helper_start:]
    next_def = helper_text.find("\ndef ", 4)
    if next_def < 0:
        next_def = helper_text.find("\n\n# ===", 4)
    helper_body = helper_text[:next_def] if next_def > 0 else helper_text
    hlines = helper_body.count('\n')
    flag = ' <<< OVER 200' if hlines > 200 else ''
    print(f"  {hlp}: {hlines} lines{flag}")
print(f"  _PREAMBLE_PATTERNS: {pat_const.count(chr(10))} lines")
