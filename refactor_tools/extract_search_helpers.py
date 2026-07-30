"""Extract 3 nested helpers from _calculate_searchability to module level.
Body at 8-space indent → dedent to 4-space for module-level function body.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'acc.py')

with open(SRC, encoding='utf-8') as f:
    text = f.read()
lines = text.splitlines(keepends=True)

# Find _calculate_searchability
search_start = search_end = None
for i, ln in enumerate(lines):
    if 'def _calculate_searchability(' in ln:
        search_start = i
    elif search_start is not None and i > search_start and ln.startswith('def '):
        search_end = i
        break

fn_lines = lines[search_start:search_end]

# Find nested defs
nested = []
for i, ln in enumerate(fn_lines):
    if ln.startswith('    def '):
        nested.append(i)

# nested[0]: _cn_card_type_matches
# nested[1]: _scope_allows_card_type
# nested[2]: _scope_matches_card

# Find main counting loop marker
main_loop = None
for i, ln in enumerate(fn_lines):
    if '# ===== 主卡组检索逻辑' in ln:
        main_loop = i
        break

cn_start = nested[0]
allows_start = nested[1]
matches_start = nested[2]

def dedent_8to4(body_lines):
    """Convert body from 8-space indent to 4-space indent.
    Lines at 8 spaces → 4 spaces; lines at 12 spaces → 8 spaces; etc.
    """
    result = []
    for ln in body_lines:
        if ln.startswith('        '):  # 8 spaces or more
            result.append('    ' + ln[8:])  # 8→4, preserves deeper indent
        elif ln.startswith('    '):  # 4 spaces
            result.append(ln)  # keep
        else:
            result.append(ln)  # blank lines etc
    return result

# Extract _cn_card_type_matches
cn_body = fn_lines[cn_start+1:allows_start]
# Find docstring end
doc_end = 0
for i, ln in enumerate(cn_body):
    if '"""' in ln:
        doc_end = i + 1
        break
cn_body_clean = cn_body[doc_end:] if doc_end else cn_body

cn_fn = [
    '\n',
    'def _search_cn_card_type_matches(card_type_name: str, scope_value: str) -> bool:\n',
    '    """CARD_TYPE中文值匹配"""\n',
] + dedent_8to4(cn_body_clean)

# Extract _scope_allows_card_type
allows_body = fn_lines[allows_start+1:matches_start]
doc_end2 = 0
in_doc = False
for i, ln in enumerate(allows_body):
    if '"""' in ln:
        if in_doc:
            doc_end2 = i + 1
            break
        in_doc = True
allows_body_clean = allows_body[doc_end2:] if doc_end2 else allows_body

allows_fn = [
    '\n',
    'def _search_scope_allows_card_type(card_type_name: str, scopes_groups) -> bool:\n',
    '    """检查scope是否允许C的卡片类型"""\n',
] + dedent_8to4(allows_body_clean)

# Fix CARD_TYPES references
CARD_TYPES_LIT = '{"MONSTER", "SPELL", "TRAP"}'
allows_fn = [ln.replace('CARD_TYPES', CARD_TYPES_LIT) for ln in allows_fn]

# Extract _scope_matches_card
matches_body = fn_lines[matches_start+1:main_loop]
doc_end3 = 0
in_doc2 = False
for i, ln in enumerate(matches_body):
    if '"""' in ln:
        if in_doc2:
            doc_end3 = i + 1
            break
        in_doc2 = True
matches_body_clean = matches_body[doc_end3:] if doc_end3 else matches_body

matches_fn = [
    '\n',
    'def _search_scope_matches_card(card, card_type_name: str, atom_scopes_groups) -> bool:\n',
    '    """检查C是否匹配atom的scope（OR-of-AND语义）"""\n',
] + dedent_8to4(matches_body_clean)

matches_fn = [ln.replace('CARD_TYPES', CARD_TYPES_LIT) for ln in matches_fn]
# Fix _cn_card_type_matches → _search_cn_card_type_matches in CALL SITES only
# Use word-boundary pattern to avoid matching the function definition itself
import re as _re2
for fn_list in [cn_fn, allows_fn, matches_fn]:
    for j in range(len(fn_list)):
        # Only replace _cn_card_type_matches when followed by ( — it's a call
        fn_list[j] = _re2.sub(r'\b_cn_card_type_matches\(', '_search_cn_card_type_matches(', fn_list[j])

# Build thin wrappers inside _calculate_searchability
thin_cn = [
    '    def _cn_card_type_matches(scope_value: str) -> bool:\n',
    '        return _search_cn_card_type_matches(card_type_name, scope_value)\n',
]
thin_allows = [
    '    def _scope_allows_card_type(scopes_groups) -> bool:\n',
    '        return _search_scope_allows_card_type(card_type_name, scopes_groups)\n',
]
thin_matches = [
    '    def _scope_matches_card(atom_scopes_groups) -> bool:\n',
    '        return _search_scope_matches_card(card, card_type_name, atom_scopes_groups)\n',
]

# Build new _calculate_searchability
preamble = fn_lines[:cn_start]  # def + docstring + card_type_name + CARD_TYPES
main_lines = fn_lines[main_loop:]

new_search = preamble + thin_cn + ['\n'] + thin_allows + ['\n'] + thin_matches + ['\n'] + main_lines

# Assemble final file
before = lines[:search_start]
after = lines[search_end:]

output_lines = before + cn_fn + allows_fn + matches_fn + ['\n'] + new_search + after
output = ''.join(output_lines)

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(output)

print(f"Done. acc.py: {output.count(chr(10))} lines")

# Validate
import subprocess
result = subprocess.run(
    [sys.executable, '-c',
     'import sys; sys.path.insert(0, "scorer"); '
     'from scoring.acc import calculate_acc; print("Import OK")'],
    cwd=ROOT, capture_output=True, text=True
)
if result.returncode != 0:
    print("STDERR:", result.stderr)
    sys.exit(1)
print(result.stdout.strip())
