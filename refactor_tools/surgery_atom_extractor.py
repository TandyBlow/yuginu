"""surgery_atom_extractor.py — atom_extractor.py 手术。

extract_atoms (755行): 按注释标记的 section (A-I) 提取为独立 helper。
每段负责一种原子类型检测→创建AtomEffect→append到atoms列表。
helper签名: (atoms, text, card, is_negate, ...) → 无返回值, 就地append。

倒序替换避免索引偏移。等价性由 refactor_equiv.py 兜底。
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'atom_extractor.py')

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()

def block(s, e):
    return ''.join(lines[s-1:e-1])

# Find extract_atoms function boundaries
fn_start = None
fn_end = None
for i, ln in enumerate(lines):
    if ln.startswith('def extract_atoms('):
        fn_start = i + 1
    if fn_start and i + 1 > fn_start:
        if ln.startswith('def parse_atoms('):
            fn_end = i + 1  # exclusive
            break

if fn_start is None or fn_end is None:
    raise SystemExit(f"FATAL: extract_atoms boundaries not found (s={fn_start}, e={fn_end})")

print(f"extract_atoms: L{fn_start}-L{fn_end-1} ({fn_end-fn_start} lines)")

# Find section markers within extract_atoms
# Each section starts with a comment like "# A. 抽卡" or "# B. 检索"
section_starts = []
for i in range(fn_start - 1, fn_end - 1):
    ln = lines[i]
    # Match section headers: "# A.", "# A2.", "# B.", "# C.", etc.
    if re.match(r'\s{4}# [A-Z]\d?\w?\.?\s', ln):
        name = ln.strip()[2:].strip()
        section_starts.append((i + 1, name))

print(f"Found {len(section_starts)} sections:")
for s, name in section_starts:
    print(f"  L{s}: {name}")

# Group sections into helpers (merge small sub-sections with their parent)
# Strategy: A-C go in one helper, D-E in another, F-I in another
# Actually, let me extract each major section (single letter) as a helper

# Map: section → (helper_name, start_line)
# Sections: A(34), A2(83), A2b(89), A3(97), B(106), B1b(179), B2(188), C(204),
#           D(291), E(347), E5(353), E2(362), E2b(373), E3(380), E4(390),
#           F(399), G(402), H(405), I(417), ...

# I'll group by major letter, merging sub-sections:
GROUPS = []
current_group = None
current_start = None

for s, name in section_starts:
    letter = name[0]  # A, B, C, etc.
    digit = name[1] if len(name) > 1 and name[1].isdigit() else None

    # Stop at section O — it's not a pattern section, just cleanup code wrapper
    if letter == 'O':
        if current_group:
            GROUPS.append((current_group, current_start, s))
        current_group = None
        break

    if digit and current_group:
        # Sub-section, extends current group
        continue
    else:
        # New major section
        if current_group:
            GROUPS.append((current_group, current_start, s))
        current_group = f'_extract_atoms_{letter.lower()}'
        current_start = s

# Last group extends to end of function
if current_group:
    GROUPS.append((current_group, current_start, fn_end))

print(f"\nGrouped into {len(GROUPS)} helpers:")
for name, s, e in GROUPS:
    nlines = e - s
    flag = ' <<< OVER 200' if nlines > 200 else ''
    print(f"  {name}: L{s}-L{e-1} ({nlines} lines){flag}")

# Build helpers (keep 4-space indent)
helpers = []
for name, s, e in GROUPS:
    body = block(s, e)
    # Need to add proper parameter list
    helpers.append(f"\ndef {name}(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):\n{body}".rstrip() + '\n')

# Build replacement calls
calls = []
for name, s, e in GROUPS:
    calls.append(f'    {name}(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)\n')

# Replace sections with calls (reverse order)
for (name, s, e), call in zip(reversed(GROUPS), reversed(calls)):
    lines[s-1:e-1] = [call]

# Find where to append helpers
# Add before parse_atoms or at end
insert_pos = len(lines)
for i in range(len(lines) - 1, -1, -1):
    if lines[i].startswith('# === surgery'):
        insert_pos = i
        break

tail = '\n\n# === surgery: atom extraction helpers ===\n'
tail += '\n'.join(helpers)
tail += '\n'

if insert_pos < len(lines):
    lines.insert(insert_pos, tail)
else:
    lines.append('\n' + tail)

new_text = ''.join(lines)

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

nlines = new_text.count('\n')
print(f"\nsurgery done: {SRC}")
print(f"  new total lines: {nlines}")
