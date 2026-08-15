from model.card import iter_effect_groups_full, get_trigger_condition, meta_value

#!/usr/bin/env python3
"""主动排查：全卡池扫描，发现所有解析异常"""
from database.card_db import TYPE_MONSTER, TYPE_TRAP, TYPE_NORMAL, TYPE_PENDULUM
import sys, re
sys.path.insert(0, '.')
from database.card_db import CardDatabase
from parser.text_parser import segment_card
from parser.text_parser._pendulum import _extract_pendulum_text

from model.card import TriggerCondition, ROW_MAIN, ROW_PENDULUM

db = CardDatabase('../cards.cdb', '../strings.conf')

anomalies = []
conn = db.conn
cur = conn.execute('SELECT id FROM datas ORDER BY id LIMIT 2000')
total = 0

for row in cur:
    total += 1
    card = db.get_card(row[0])
    if not card: continue
    
    # Skip normal monsters (no effects expected)
    if card.ctype & TYPE_NORMAL: continue

    # 灵摆段文本：cdesc 内嵌（str1 本库为标签列不可信，card.cpend 恒空）
    pend_text = _extract_pendulum_text(card)[1] if card.ctype & TYPE_PENDULUM else ""

    try:
        card = segment_card(card)
    except Exception as e:
        anomalies.append((card.cname, card.cid, f'CRASH: {e}'))
        continue

    # Anomaly 4: Pendulum - check once per card, not per effect
    if card.ctype & TYPE_PENDULUM and len(pend_text) > 10:
        if not card.ceffects[ROW_PENDULUM]:
            anomalies.append((card.cname, card.cid, 'Pendulum text but zero pendulum_effects'))

    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full).name if get_trigger_condition(full) != TriggerCondition.UNKNOWN else 'NONE'

        # Anomaly 1: Has atoms but UNKNOWN trigger
        if tc == 'UNKNOWN' and len(atoms) > 0:
            atom_val = sum(abs(a.base_value) for a in atoms if a.base_value != 0)
            if atom_val > 0.5:
                anomalies.append((card.cname, card.cid, f'UNKNOWN+atoms({atom_val:.1f}): {[a.type for a in atoms[:3]]}'))

        # Anomaly 2: MONSTER with IGNITION but SS=0
        if card.ctype & TYPE_MONSTER and tc == 'IGNITION' and meta_value(full, 'SPELL_SPEED', 1) == 0:
            anomalies.append((card.cname, card.cid, f'MONSTER IGNITION SS=0'))

        # Anomaly 3: Has costs but no atoms (pure cost effect?)
        if len(meta_value(full, 'COSTS', [])) > 0 and len(atoms) == 0:
            cost_val = sum(abs(c.quantity) for c in meta_value(full, 'COSTS', []))
            if cost_val > 0:
                anomalies.append((card.cname, card.cid, f'Costs but no atoms: {[c.type for c in meta_value(full, "COSTS", [])]}'))

        # Anomaly 4: Pendulum card with meaningful pendulum text but no pendulum_effects
        if card.ctype & TYPE_PENDULUM and len(pend_text) > 10:
            if not card.ceffects[ROW_PENDULUM]:
                anomalies.append((card.cname, card.cid, f'Pendulum text but zero pendulum_effects'))

        # Anomaly 5: Trap with SS=1 (should usually be 2)
        if card.ctype & TYPE_TRAP and meta_value(full, 'SPELL_SPEED', 1) == 1:
            if tc not in ('IGNITION', 'UNKNOWN'):
                anomalies.append((card.cname, card.cid, f'TRAP SS=1 TC={tc}'))

# Group by anomaly type
by_type = {}
for name, cid, desc in anomalies:
    key = desc.split(':')[0]
    by_type.setdefault(key, []).append((name, cid, desc))

with open('_anomalies.txt', 'w', encoding='utf-8') as f:
    f.write(f'Total cards checked: {total}\n')
    f.write(f'Total anomalies: {len(anomalies)}\n\n')
    for key, items in sorted(by_type.items(), key=lambda x: -len(x[1])):
        f.write(f'=== {key}: {len(items)} cards ===\n')
        for name, cid, desc in items[:10]:
            f.write(f'  [{cid}] {name}: {desc}\n')
        if len(items) > 10:
            f.write(f'  ... and {len(items)-10} more\n')
        f.write('\n')

print(f'Checked {total} cards, found {len(anomalies)} anomalies')
for key, items in sorted(by_type.items(), key=lambda x: -len(x[1])):
    print(f'  {key}: {len(items)}')
print('Details in _anomalies.txt')
