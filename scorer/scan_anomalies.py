#!/usr/bin/env python3
"""主动排查：全卡池扫描，发现所有解析异常"""
import sys, re
sys.path.insert(0, '.')
from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from model.card import TriggerCondition, CardType, MonsterType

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
    if card.monster_type == MonsterType.NORMAL: continue
    if card.monster_type and card.monster_type.name == 'NORMAL': continue
    
    try:
        card.effects = segment_effects(card)
    except Exception as e:
        anomalies.append((card.name, card.id, f'CRASH: {e}'))
        continue
    
    # Anomaly 4: Pendulum - check once per card, not per effect
    if card.pendulum_scale is not None and card.pendulum_effect and card.pendulum_effect.strip():
        if len(card.pendulum_effect.strip()) > 10 and card.pendulum_effect.strip() not in ('不能使用', '不能使用。'):
            if len(card.pendulum_effects) == 0:
                anomalies.append((card.name, card.id, 'Pendulum text but zero pendulum_effects'))
    
    for e in card.effects:
        tc = e.trigger_condition.name if e.trigger_condition else 'NONE'
        
        # Anomaly 1: Has atoms but UNKNOWN trigger
        if tc == 'UNKNOWN' and len(e.atoms) > 0:
            atom_val = sum(abs(a.base_value) for a in e.atoms if a.base_value != 0)
            if atom_val > 0.5:
                anomalies.append((card.name, card.id, f'UNKNOWN+atoms({atom_val:.1f}): {[a.type for a in e.atoms[:3]]}'))
        
        # Anomaly 2: MONSTER with IGNITION but SS=0
        if card.card_type == CardType.MONSTER and tc == 'IGNITION' and e.spell_speed == 0:
            anomalies.append((card.name, card.id, f'MONSTER IGNITION SS=0'))
        
        # Anomaly 3: Has costs but no atoms (pure cost effect?)
        if len(e.costs) > 0 and len(e.atoms) == 0:
            cost_val = sum(abs(c.quantity) for c in e.costs)
            if cost_val > 0:
                anomalies.append((card.name, card.id, f'Costs but no atoms: {[c.type for c in e.costs]}'))
        
        # Anomaly 4: Pendulum card with meaningful pendulum text but no pendulum_effects
        if card.pendulum_scale is not None and card.pendulum_effect and card.pendulum_effect.strip():
            # Skip "不能使用" placeholder texts
            if len(card.pendulum_effect.strip()) > 10 and card.pendulum_effect.strip() not in ('不能使用', '不能使用。'):
                if len(card.pendulum_effects) == 0:
                    anomalies.append((card.name, card.id, f'Pendulum text but zero pendulum_effects'))
        
        # Anomaly 5: Trap with SS=1 (should usually be 2)
        if card.card_type == CardType.TRAP and e.spell_speed == 1:
            if tc not in ('IGNITION', 'UNKNOWN'):
                anomalies.append((card.name, card.id, f'TRAP SS=1 TC={tc}'))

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
