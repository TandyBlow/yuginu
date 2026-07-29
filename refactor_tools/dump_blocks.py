"""dump pure-move 候选的块清单 (name:size), 供设计分组用。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import parse_blocks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PURE_MOVE = [
    'scorer/scoring/eff.py', 'scorer/scoring/coherence.py', 'scorer/scoring/aggregator.py',
    'scorer/probability_tables.py', 'scorer/sync_check.py', 'scorer/audit_parser.py',
    'scorer/utils.py', 'scorer/parser/lock_extractor.py', 'scorer/parser/anaphoric_resolver.py',
    'scorer/parser/legacy_parser.py', 'scorer/parser/regex_library.py', 'scorer/parser/template_regex.py',
    'scorer/synergy/causal_chain.py', 'scorer/synergy/combo_search/moves.py',
]
for rel in PURE_MOVE:
    path = os.path.join(ROOT, rel.replace('/', os.sep))
    with open(path, encoding='utf-8') as f:
        text = f.read()
    blocks = parse_blocks(text)
    # 保持源顺序
    lines = text.splitlines()
    order = []
    for name, b in blocks.items():
        # 找块在源中的起始行号
        idx = next((i for i, ln in enumerate(lines) if ln.startswith(('def ' + name + '(','class ' + name, name + ' =', name + ':', '@')) and name in ln), 0)
        order.append((idx, name, b.count('\n') + 1))
    order.sort()
    parts = [f"{n}:{s}" for _, n, s in order]
    print(f"\n{rel}  (total={text.count(chr(10))+1})")
    print(", ".join(parts))
