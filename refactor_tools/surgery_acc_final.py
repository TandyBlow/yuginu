"""Final surgery on acc.py: _calculate_searchability + _calculate_cond_table_penalty.

Extracts nested helpers from _calculate_searchability and splits
_calculate_cond_table_penalty at its natural midpoint.
"""
import os, sys, textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'acc.py')

with open(SRC, encoding='utf-8') as f:
    text = f.read()
lines = text.splitlines(keepends=True)

# ── Locate _calculate_searchability ──
search_start = None
for i, ln in enumerate(lines):
    if 'def _calculate_searchability(' in ln:
        search_start = i
    if search_start is not None and i > search_start and ln.startswith('def '):
        search_end = i
        break

print(f"_calculate_searchability: lines {search_start+1}-{search_end}")
fn_lines = lines[search_start:search_end]

# Find nested defs within the function
nested_defs = []
for i, ln in enumerate(fn_lines):
    if ln.startswith('    def '):
        nested_defs.append((i, ln.strip()))

print("Nested helpers:")
for idx, name in nested_defs:
    print(f"  offset {idx}: {name}")

# The 3 nested helpers are at offsets within fn_lines
# _cn_card_type_matches: nested_defs[0]
# _scope_allows_card_type: nested_defs[1]
# _scope_matches_card: nested_defs[2]
# Main loop starts after nested_defs[2] ends

assert len(nested_defs) >= 3, f"Expected 3 nested helpers, found {len(nested_defs)}"

cn_start = nested_defs[0][0]
allows_start = nested_defs[1][0]
matches_start = nested_defs[2][0]

# Find the main loop marker
main_loop = None
for i, ln in enumerate(fn_lines):
    if '# ===== 主卡组检索逻辑' in ln:
        main_loop = i
        break
assert main_loop is not None

# Extract nested helpers with proper dedenting (8→4 spaces)
def dedent4(body_lines):
    """Dedent from 8 spaces to 4 spaces."""
    result = []
    for ln in body_lines:
        if ln.startswith('        '):  # 8 spaces
            result.append('    ' + ln[8:])
        elif ln.startswith('    '):  # 4 spaces (e.g. def line already handled separately)
            result.append(ln[4:])
        else:
            result.append(ln)
    return result

# _cn_card_type_matches body (after the def line)
cn_body_lines = fn_lines[cn_start+1:allows_start]
# Find the function body start (after the docstring)
cn_body_start = 0
for i, ln in enumerate(cn_body_lines):
    if '"""' in ln and i > 0:
        cn_body_start = i + 1
        break
    if ln.strip().startswith('if ') or ln.strip().startswith('return'):
        cn_body_start = i
        break

cn_fn = [
    '\n',
    'def _search_cn_card_type_matches(card_type_name: str, scope_value: str) -> bool:\n',
    '    """CARD_TYPE中文值匹配（spec match_single_scope CARD_TYPE分支）"""\n',
] + dedent4(cn_body_lines[cn_body_start:])

# _scope_allows_card_type body
allows_body_lines = fn_lines[allows_start+1:matches_start]
# Find docstring end
doc_end = 0
in_doc = False
for i, ln in enumerate(allows_body_lines):
    if '"""' in ln:
        if in_doc:
            doc_end = i + 1
            break
        in_doc = True

allows_fn = [
    '\n',
    'def _search_scope_allows_card_type(card_type_name: str, scopes_groups) -> bool:\n',
    '    """检查scope是否允许C的卡片类型"""\n',
] + dedent4(allows_body_lines[doc_end:])

# Fix: CARD_TYPES reference → inline
allows_fn = [ln.replace('CARD_TYPES', '{"MONSTER", "SPELL", "TRAP"}') for ln in allows_fn]

# _scope_matches_card body
matches_body_lines = fn_lines[matches_start+1:main_loop]
# Find docstring end
doc_end2 = 0
in_doc2 = False
for i, ln in enumerate(matches_body_lines):
    if '"""' in ln:
        if in_doc2:
            doc_end2 = i + 1
            break
        in_doc2 = True

matches_fn = [
    '\n',
    'def _search_scope_matches_card(card, card_type_name: str, atom_scopes_groups) -> bool:\n',
    '    """检查C是否匹配atom的scope（OR-of-AND语义）"""\n',
] + dedent4(matches_body_lines[doc_end2:])

# Fix: CARD_TYPES reference → inline
matches_fn = [ln.replace('CARD_TYPES', '{"MONSTER", "SPELL", "TRAP"}') for ln in matches_fn]

# ── Build the new _calculate_searchability ──
# Keep: def + docstring + card_type_name + CARD_TYPES + 3 thin nested helpers + main loop
preamble_part = fn_lines[:cn_start]  # def + docstring + card_type_name + CARD_TYPES

# Thin nested helpers that delegate to module-level functions
thin_helpers = [
    '\n',
    '    def _cn_card_type_matches(scope_value: str) -> bool:\n',
    '        return _search_cn_card_type_matches(card_type_name, scope_value)\n',
    '\n',
    '    def _scope_allows_card_type(scopes_groups) -> bool:\n',
    '        return _search_scope_allows_card_type(card_type_name, scopes_groups)\n',
    '\n',
    '    def _scope_matches_card(atom_scopes_groups) -> bool:\n',
    '        return _search_scope_matches_card(card, card_type_name, atom_scopes_groups)\n',
]

# Main counting loop + everything after it
main_loop_lines = fn_lines[main_loop:]

new_search_fn = preamble_part + thin_helpers + ['\n'] + main_loop_lines

# ── Handle _calculate_cond_table_penalty ──
# Find it
cond_start = None
for i, ln in enumerate(lines):
    if 'def _calculate_cond_table_penalty(' in ln:
        cond_start = i
    if cond_start is not None and i > cond_start and ln.startswith('def '):
        cond_end = i
        break

print(f"\n_calculate_cond_table_penalty: lines {cond_start+1}-{cond_end}")
cond_fn_lines = lines[cond_start:cond_end]

# Find a split point: after "penalty=0" or around middle
# The function has a big conditional lookup table then calculation
# Let's find # spec or # P* comment lines as section markers
mid = len(cond_fn_lines) // 2
# Find the nearest blank line after mid
split_at = mid
for i in range(mid, len(cond_fn_lines)):
    if cond_fn_lines[i].strip() == '':
        split_at = i
        break

print(f"Splitting cond at offset {split_at} (mid={mid})")

# Build cond helper from the second half (body at 4-space → keep as-is for function body)
cond_body2 = cond_fn_lines[split_at:]
cond_helper = (
    ['\n',
     'def _cond_penalty_postprocess(card, deck, penalty, conditions_found, has_mandatory_negate, has_destruction_protection):\n',
     '    """COND惩罚后处理: 特殊折扣 + 归一化"""\n']
    + cond_body2  # Already at correct indentation (4-space = function body)
)

# Rebuild _calculate_cond_table_penalty as first half + call
new_cond_fn = cond_fn_lines[:split_at] + [
    '\n',
    '    return _cond_penalty_postprocess(card, deck, penalty, conditions_found, has_mandatory_negate, has_destruction_protection)\n',
]

# ── Assemble ──
before_search = lines[:search_start]
after_search_before_cond = lines[search_end:cond_start]
after_cond = lines[cond_end:]

output_lines = (
    before_search
    + cn_fn
    + allows_fn
    + matches_fn
    + ['\n']
    + new_search_fn
    + after_search_before_cond
    + cond_helper
    + ['\n']
    + new_cond_fn
    + after_cond
)

output = ''.join(output_lines)
with open(SRC, 'w', encoding='utf-8') as f:
    f.write(output)

print(f"\nDone. New acc.py: {output.count(chr(10))} lines")

# Validate
import subprocess
result = subprocess.run(
    [sys.executable, '-c',
     'import sys; sys.path.insert(0, "scorer"); '
     'from scoring.acc import calculate_acc; '
     'print("Import OK")'],
    cwd=ROOT, capture_output=True, text=True
)
if result.returncode != 0:
    print("STDERR:", result.stderr)
    sys.exit(1)
print(result.stdout.strip())

# Check block sizes
sys.path.insert(0, os.path.join(ROOT, 'refactor_tools'))
from _slicer import parse_blocks
with open(SRC, encoding='utf-8') as f:
    blocks = parse_blocks(f.read())
print("=== Block sizes ===")
oversized = []
for name, block in blocks.items():
    nl = block.count('\n')
    flag = '  <<< OVER 200' if nl > 200 else ''
    if nl > 200:
        oversized.append((name, nl))
    print(f"  {name:45s} {nl:4d} lines{flag}")
if oversized:
    print(f"\nOVERSIZED: {oversized}")
else:
    print("\n✓ All blocks under 200!")
