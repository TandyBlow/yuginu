#!/usr/bin/env python3
"""_verify_deck_distinguish.py — E4 卡组区分度 spot-check

历史基准：能玩卡组 deck_total 应显著高于随机垃圾卡组（能玩~50.4 > 垃圾~35.3）。
验证 2D ceffects 迁移后区分度不回归。
"""
import sys, os, io, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase, TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
from parser.text_parser import segment_effects
from scoring.aggregator import score_deck

db = CardDatabase(os.path.join(os.path.dirname(__file__), 'cards.cdb'),
                  os.path.join(os.path.dirname(__file__), 'strings.conf'))

def load_and_score(ids):
    deck = []
    for cid in ids:
        c = db.get_card(cid)
        if c is None:
            continue
        try:
            c.ceffects = segment_effects(c)
        except Exception:
            continue
        deck.append(c)
    result = score_deck(deck, None)
    return result['deck_total'], result

def read_ids(path):
    ids = []
    with open(path, encoding='utf-8', errors='replace') as f:
        for ln in f:
            ln = ln.strip()
            if not ln or ln.startswith('#') or ln.startswith('!'):
                continue
            try:
                ids.append(int(ln))
            except ValueError:
                pass
    return ids

# 好卡组：他妈西（历史基准 59.7）
tmx_path = os.path.join(os.path.dirname(__file__), 'decks', '他妈西.ydk')
if os.path.exists(tmx_path):
    t_total, t_result = load_and_score(read_ids(tmx_path))
    print(f'他妈西 deck_total: {t_total:.1f}')
else:
    t_total = None
    print('他妈西.ydk 不存在')

# 好卡组：best_deck.ydk（GA 最优）
best_path = os.path.join(os.path.dirname(__file__), 'best_deck.ydk')
if os.path.exists(best_path):
    b_total, _ = load_and_score(read_ids(best_path))
    print(f'best_deck deck_total: {b_total:.1f}')
else:
    b_total = None
    print('best_deck.ydk 不存在')

# 垃圾卡组：随机抽样 40 张有效卡（怪/魔/陷）
all_ids = [r[0] for r in db.conn.execute('SELECT id FROM datas ORDER BY id')]
random.seed(42)
valid = []
for cid in all_ids:
    c = db.get_card(cid)
    if c is None:
        continue
    if c.ctype & (TYPE_MONSTER | TYPE_SPELL | TYPE_TRAP):
        valid.append(cid)
    if len(valid) >= 5000:
        break
garbage = random.sample(valid, 40)
g_total, _ = load_and_score(garbage)
print(f'random-garbage deck_total: {g_total:.1f}')

print()
if t_total is not None and g_total is not None:
    print(f'他妈西({t_total:.1f}) vs 垃圾({g_total:.1f}) -> {"OK 区分度保留" if t_total > g_total else "FAIL 区分度反转"}')
elif b_total is not None and g_total is not None:
    print(f'best({b_total:.1f}) vs 垃圾({g_total:.1f}) -> {"OK" if b_total > g_total else "FAIL"}')
