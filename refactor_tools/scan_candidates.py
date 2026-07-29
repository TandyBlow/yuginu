"""scan_candidates.py — 扫描中量候选文件, 分类纯搬运 vs 需手术。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import parse_blocks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANDIDATES = [
    'scorer/scoring/eff.py', 'scorer/scoring/coherence.py', 'scorer/scoring/aggregator.py',
    'scorer/probability_tables.py', 'scorer/sync_check.py', 'scorer/audit_parser.py',
    'scorer/utils.py',
    'scorer/database/card_db.py', 'scorer/database/card_search.py',
    'scorer/registry/atom_catalog.py',
    'scorer/parser/scope_extractor.py', 'scorer/parser/lock_extractor.py',
    'scorer/parser/cost_extractor.py', 'scorer/parser/atom_missing.py',
    'scorer/parser/anaphoric_resolver.py', 'scorer/parser/legacy_parser.py',
    'scorer/parser/regex_library.py', 'scorer/parser/template_regex.py',
    'scorer/synergy/causal_chain.py', 'scorer/synergy/combo_search/moves.py',
]
for rel in CANDIDATES:
    path = os.path.join(ROOT, rel.replace('/', os.sep))
    with open(path, encoding='utf-8') as f:
        text = f.read()
    blocks = parse_blocks(text)
    total = text.count('\n') + 1
    sizes = sorted(((b.count('\n') + 1, n) for n, b in blocks.items()), reverse=True)
    mx = sizes[0][0] if sizes else 0
    over = [(n, s) for s, n in sizes if s > 200]
    kind = 'SURGERY' if over else 'pure-move'
    print(f"{rel:48s} total={total:4d} blocks={len(blocks):3d} max={mx:4d} {kind} {over if over else ''}")
