"""一次性验证：card_type 位掩码重构后，全 pipeline 打分不崩 + P24-G13 分支激活"""
import sys
import time

sys.path.insert(0, 'scorer')

from database.card_db import CardDatabase, determine_card_type
from parser.text_parser import segment_effects
from scoring.aggregator.score_card import score_card
from scoring.icp._frequency_helpers import aggregate_frequency_multiplier

db = CardDatabase('scorer/cards.cdb', 'strings.conf')
ids = [r[0] for r in db.conn.execute("SELECT id FROM datas ORDER BY id LIMIT 120")]

cards = []
for cid in ids:
    c = db.get_card(cid)
    if c is None:
        continue
    c.effects = segment_effects(c)
    cards.append(c)

# 1) 位掩码一致性：card_type 与 card_type_name 必须符合 database.md 判定
bad = 0
for c in cards:
    expect = determine_card_type(c.card_type)
    if c.card_type_name != expect:
        bad += 1
        print(f'  NAME MISMATCH {c.id}: {c.card_type_name} vs {expect}')
print(f'[1] 位掩码→名称一致性: {len(cards)-bad}/{len(cards)} 通过')

# 2) 全 pipeline 打分
deck = cards[:40]
t0 = time.time()
ok = 0
first_keys = None
for c in cards:
    try:
        r = score_card(c, deck)
        if first_keys is None:
            first_keys = sorted(r.keys())
        ok += 1
    except Exception as e:
        import traceback
        print(f'  FAIL {c.id} {c.name}: {type(e).__name__}: {e}')
        traceback.print_exc()
        break
dt = time.time() - t0
print(f'[2] 完整打分: {ok}/{len(cards)} 成功, 耗时 {dt:.1f}s')
print(f'    score_card keys: {first_keys}')

# 3) P24-G13 / 魔陷天然一次性 分支是否激活（改动前恒 False → 0 触发）
cnt_ss15 = 0
cnt_st10 = 0
for c in cards:
    for e in c.effects:
        m = aggregate_frequency_multiplier(e, c)
        if m == 1.5:
            cnt_ss15 += 1
        if m == 1.0 and (c.card_type & (0x2 | 0x4)):
            cnt_st10 += 1
print(f'[3] P24-G13 SS_SELF×1.5 触发 {cnt_ss15} 次; 魔陷×1.0 触发 {cnt_st10} 次')
