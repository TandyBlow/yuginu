#!/usr/bin/env python3
"""临时: 单卡 ICP 分解诊断 — 对照框架"""
import sys, os, io
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.icp import calculate_icp
from probability_tables import TIMING_WINDOW

db = CardDatabase('scorer/cards.cdb', 'strings.conf')

targets = ['灰流丽', '增殖的G', '墓穴的指名者', 'K9-EX强制解除', '灾厄之星 提·丰']

for name in targets:
    card = db.get_card_by_name(name)
    if not card:
        print(f"[缺] {name}")
        continue
    card.effects = segment_effects(card)
    icp = calculate_icp(card, deck=[])
    print(f"\n=== {name}  ICP={icp:.2f} ===")
    for i, eff in enumerate(card.effects):
        tc = eff.trigger_condition.name if hasattr(eff.trigger_condition, 'name') else str(eff.trigger_condition)
        tw = getattr(eff, 'timing_window', None)
        tw_val = TIMING_WINDOW.get(tc, '?') if tc in TIMING_WINDOW else (tw if tw is not None else '?')
        atoms = [(a.type, round(a.base_value, 2)) for a in getattr(eff, 'atoms', [])]
        costs = [(c.type, c.quantity, c.availability_factor) for c in getattr(eff, 'costs', [])]
        print(f"  eff{i}: tc={tc} timing_window表值={tw_val} alt={'Y' if eff.alternative_trigger else 'N'}")
        print(f"    atoms={atoms}")
        if costs:
            print(f"    costs={costs}")
