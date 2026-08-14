#!/usr/bin/env python3
"""capture_ceffects_shape.py — 捕获 ceffects 结构形状指纹（补 refactor_equiv 只测打分不测 parser 结构的盲区）。

用法（固定 PYTHONHASHSEED=0，与 refactor_equiv 同采样）:
  PYTHONHASHSEED=0 python tools/capture_ceffects_shape.py

输出 refactor_oracle/ceffects_shape.json：每卡 ceffects 各行的效果组结构——
effect_id / 原子 type 序列 / 原子 effect_id·seq / trigger / spell_speed / is_mandatory /
condition_text / cost_text / effect_text / costs 数量。
Phase 4 原子平铺后用同一脚本（改读平铺行 + EffectMeta）对比，0 mismatch = 结构等价。
"""
import os
import sys
import io
import json
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCORER = os.path.join(ROOT, 'scorer')
sys.path.insert(0, SCORER)
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase, determine_monster_type, TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
from parser.text_parser import segment_card
from model.card import get_trigger_condition

CDB = os.path.join(SCORER, 'cards.cdb')
STRINGS = os.path.join(ROOT, 'strings.conf')
ORACLE = os.path.join(ROOT, 'refactor_oracle', 'ceffects_shape.json')
PER_BUCKET = 8


def select_sample(db):
    ids = [r[0] for r in db.conn.execute("SELECT id FROM datas ORDER BY id")]
    buckets = defaultdict(list)
    for cid in ids:
        c = db.get_card(cid)
        if c is None:
            continue
        if not (c.ctype & (TYPE_MONSTER | TYPE_SPELL | TYPE_TRAP)):
            continue
        try:
            ctype = c.card_type_name
        except ValueError:
            ctype = 'OTHER'
        key = (ctype, determine_monster_type(c.ctype) or '-')
        if len(buckets[key]) < PER_BUCKET:
            buckets[key].append(cid)
    sample = []
    for k in sorted(buckets):
        sample.extend(buckets[k])
    return sorted(sample)


def shape_one(card):
    """dump 卡 ceffects 结构形状（Effect 结构版，Phase 4 前基准）。"""
    rows = []
    for row_idx, row in enumerate(card.ceffects):
        groups = []
        for eff in row:
            tc = get_trigger_condition(eff)
            groups.append({
                'effect_id': eff.id,
                'atoms': [a.type for a in eff.atoms],
                'atom_effect_ids': [a.effect_id for a in eff.atoms],
                'atom_seqs': [a.seq for a in eff.atoms],
                'trigger': tc.name if tc else None,
                'spell_speed': eff.spell_speed,
                'is_mandatory': eff.is_mandatory,
                'condition_text': eff.condition_text,
                'cost_text': eff.cost_text,
                'effect_text': eff.effect_text,
                'costs': len(eff.costs),
            })
        rows.append({'row': row_idx, 'n_groups': len(groups), 'groups': groups})
    return rows


def main():
    db = CardDatabase(CDB, STRINGS)
    sample = select_sample(db)
    shape = {}
    for cid in sample:
        c = db.get_card(cid)
        if c is None:
            continue
        c = segment_card(c)
        shape[str(cid)] = shape_one(c)
    os.makedirs(os.path.dirname(ORACLE), exist_ok=True)
    with open(ORACLE, 'w', encoding='utf-8') as f:
        json.dump({'sample_ids': sample, 'shape': shape}, f, ensure_ascii=False, indent=1)
    print(f'captured {len(shape)} cards -> {ORACLE}')


if __name__ == '__main__':
    main()
