"""surgery_text_parser2.py — text_parser.py 第二轮手术。

在 surgery_text_parser.py 之后运行。拆:
  _parse_single_effect (592行): 抽 3 helper → 主函数 ~90行
  _segment_text (211行): 抽 "此外" 逻辑 → ~130行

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
# 1. _parse_single_effect 手术 — 所在行号需重新 grep
# ============================================================

# Find the line numbers of _parse_single_effect after first surgery
eff_start = None
eff_end = None
for i, ln in enumerate(lines):
    if ln.startswith('def _parse_single_effect('):
        eff_start = i + 1  # 1-indexed
    if eff_start and ln.startswith('def _extract_activation_source('):
        eff_end = i + 1  # 1-indexed (exclusive)
        break

if eff_start is None or eff_end is None:
    raise SystemExit(f"FATAL: cannot find _parse_single_effect (start={eff_start}, end={eff_end})")

print(f"_parse_single_effect: lines {eff_start}-{eff_end-1} ({eff_end-eff_start} lines)")

# Find section markers within _parse_single_effect
# Section: 效果属性 (spell_speed etc) through self-summon trigger
props_start = None
props_end = None
atoms_start = None
atoms_end = None
post_start = None
post_end = None

for i in range(eff_start - 1, eff_end - 1):
    ln = lines[i]
    if props_start is None and '# 效果属性' in ln:
        props_start = i + 1  # 1-indexed
    if props_start and props_end is None and '# P49-FIX-1: activation_source' in ln:
        props_end = i + 1  # 1-indexed (exclusive)
    if atoms_start is None and 'eff.self_lock = extract_locks(' in ln:
        atoms_start = i + 1
    if atoms_start and atoms_end is None and '# P21-P22: "再"语义消歧' in ln:
        atoms_end = i + 1
    if post_start is None and '# P21-P22' in ln and '"再"语义消歧' in ln:
        post_start = i + 1
    if post_start and post_end is None and i + 1 == eff_end - 1:
        post_end = eff_end  # last line of function

# Fallback: find boundaries by content patterns
# Props: from "效果属性" to "eff.trigger_constraint" section end
for i in range(eff_start - 1, eff_end - 1):
    ln = lines[i]
    if props_start is None and 'eff.spell_speed = spell_speed(' in ln:
        props_start = i + 1
    if props_start and props_end is None and i > props_start and 'eff.self_lock = extract_locks(' in ln:
        props_end = i + 1

# Atoms: from self_lock to "再"
for i in range(eff_start - 1, eff_end - 1):
    ln = lines[i]
    if atoms_start is None and 'eff.self_lock = extract_locks(' in ln:
        atoms_start = i + 1
    if atoms_start and atoms_end is None and i > atoms_start and '再' in ln and '语义消歧' in lines[i] if '语义消歧' in ln else False:
        atoms_end = i + 1

# Post: from "再" to end of function
for i in range(eff_start - 1, eff_end - 1):
    ln = lines[i]
    if post_start is None and '# P21-P22' in ln:
        post_start = i + 1
    if post_start and post_end is None and i + 1 == eff_end - 1:
        # Check if we're at "return eff" or the discard check
        if 'return eff' in ln or 'return None' in ln:
            post_end = i + 2  # exclusive, include the return

if props_start is None or props_end is None:
    raise SystemExit(f"FATAL: cannot find props section (s={props_start}, e={props_end})")
if atoms_start is None or atoms_end is None:
    raise SystemExit(f"FATAL: cannot find atoms section (s={atoms_start}, e={atoms_end})")
if post_start is None or post_end is None:
    # Fallback: post section goes to end of function
    post_start = atoms_end
    post_end = eff_end

print(f"  props: L{props_start}-L{props_end-1} ({props_end-props_start} lines)")
print(f"  atoms: L{atoms_start}-L{atoms_end-1} ({atoms_end-atoms_start} lines)")
print(f"  post:  L{post_start}-L{post_end-1} ({post_end-post_start} lines)")

# Extract helpers (keep 4-space indent)
props_body = block(props_start, props_end)
atoms_body = block(atoms_start, atoms_end)
# Post section needs the "return eff" to stay in main
# Check if post_end captures the return
post_body = block(post_start, post_end)
# If post_body ends with "return eff", strip it for the helper
post_body_stripped = post_body
if 'return eff' in lines[post_end-2]:  # second-to-last line of post section
    post_body_stripped = block(post_start, post_end - 1)  # exclude return line

helpers = []
helpers.append(f"\ndef _parse_effect_properties(eff, text, card):\n{props_body}".rstrip() + '\n')
helpers.append(f"\ndef _parse_effect_atoms_costs(eff, text, card):\n{atoms_body}".rstrip() + '\n')
helpers.append(f"\ndef _parse_effect_postprocess(eff, text, card):\n{post_body_stripped}".rstrip() + '\n')

# Replace sections with calls (reverse order)
call_post = '    _parse_effect_postprocess(eff, text, card)\n'
call_atoms = '    _parse_effect_atoms_costs(eff, text, card)\n'
call_props = '    _parse_effect_properties(eff, text, card)\n'

# Reverse order replacement
lines[post_start-1:post_end-1] = [call_post]
lines[atoms_start-1:atoms_end-1] = [call_atoms]
lines[props_start-1:props_end-1] = [call_props]

# ============================================================
# 2. _segment_text 手术 — 找 "此外" 逻辑段
# ============================================================

# Find _segment_text
seg_start = None
for i, ln in enumerate(lines):
    if ln.startswith('def _segment_text('):
        seg_start = i + 1
        break

if seg_start:
    # Find the "此外" block (about 100 lines of split logic)
    furthermore_start = None
    furthermore_end = None
    for i in range(seg_start - 1, min(seg_start + 200, len(lines))):
        ln = lines[i]
        if furthermore_start is None and '此外' in ln and 'parts = re.split' in ln:
            furthermore_start = i + 1
        if furthermore_start and furthermore_end is None and i > furthermore_start and 'if not segments and text:' in ln:
            furthermore_end = i + 1  # exclusive
            break

    if furthermore_start and furthermore_end:
        furthermore_body = block(furthermore_start, furthermore_end)
        helpers.append(f"\ndef _handle_furthermore_split(text, segments):\n{furthermore_body}".rstrip() + '\n')
        call_furthermore = '        segments = _handle_furthermore_split(text, segments)\n'
        lines[furthermore_start-1:furthermore_end-1] = [call_furthermore]
        print(f"  furthermore: L{furthermore_start}-L{furthermore_end-1} ({furthermore_end-furthermore_start} lines)")
    else:
        print("  WARNING: cannot find furthermore block — skipping _segment_text surgery")

# ============================================================
# 3. Assemble
# ============================================================

# Find where to append helpers (before the existing surgery helpers)
# Look for "# === surgery extraction:" marker
insert_pos = len(lines)
for i in range(len(lines) - 1, -1, -1):
    if '# === surgery extraction:' in lines[i]:
        insert_pos = i
        break

# Insert helpers before existing surgery markers
tail = '\n'.join(helpers) + '\n\n'
if insert_pos < len(lines):
    lines.insert(insert_pos, tail)
else:
    lines.append('\n' + tail)

new_text = ''.join(lines)

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

nlines = new_text.count('\n')
print(f"\nsurgery2 done: {SRC}")
print(f"  new total lines: {nlines}")
