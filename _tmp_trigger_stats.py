"""临时脚本：统计 trigger 家族字段的真实分布（决定 TRIGGER 原子 payload 形状）"""
import os, sys, time
from collections import Counter
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scorer"))

from database.card_db import CardDatabase
from parser.text_parser import segment_effects

db = CardDatabase(os.path.join(ROOT, "cards.cdb"), os.path.join(ROOT, "strings.conf"))
ids = [r[0] for r in db.conn.execute("SELECT id FROM datas ORDER BY id")]
print(f"total cards: {len(ids)}")

SAMPLE = int(sys.argv[1]) if len(sys.argv) > 1 else 3000

n_effects = 0
n_non_unknown = 0
n_compound = 0
n_alt = 0
n_constraint = 0
n_subject = 0
n_on_targeted_sub = 0
tc_counter = Counter()
t0 = time.time()
for i, cid in enumerate(ids[:SAMPLE]):
    card = db.get_card(cid)
    if card is None:
        continue
    try:
        card.ceffects = segment_effects(card)
    except Exception as e:
        print(f"  crash {cid}: {e!r}")
        continue
    for row in card.ceffects:
        for eff in row:
            if not isinstance(eff, object) or not hasattr(eff, 'trigger_condition'):
                continue
            n_effects += 1
            tc = eff.trigger_condition
            if tc is not None and tc.name != 'UNKNOWN':
                n_non_unknown += 1
                tc_counter[tc.name] += 1
            if eff.compound_trigger is not None:
                n_compound += 1
            if eff.alternative_trigger is not None:
                n_alt += 1
            if eff.trigger_constraint is not None:
                n_constraint += 1
            if eff.trigger_subject is not None:
                n_subject += 1
            if getattr(eff, 'on_targeted_sub_type', ''):
                n_on_targeted_sub += 1
dt = time.time() - t0
print(f"\nparsed {SAMPLE} cards in {dt:.1f}s  ({dt/max(SAMPLE,1):.3f}s/card)")
print(f"effects total: {n_effects}")
print(f"  non-UNKNOWN trigger: {n_non_unknown} ({100*n_non_unknown/max(n_effects,1):.1f}%)")
print(f"  compound_trigger non-null: {n_compound}")
print(f"  alternative_trigger non-null: {n_alt}")
print(f"  trigger_constraint non-null: {n_constraint}")
print(f"  trigger_subject non-null: {n_subject} ({100*n_subject/max(n_effects,1):.1f}%)")
print(f"  on_targeted_sub_type: {n_on_targeted_sub}")
print(f"\ntop 25 trigger names:")
for name, cnt in tc_counter.most_common(25):
    print(f"  {name}: {cnt}")
