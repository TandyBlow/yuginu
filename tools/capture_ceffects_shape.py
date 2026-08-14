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
from model.card import iter_effect_groups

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
    """dump 卡 ceffects 结构形状（Phase 4 平铺版：iter_effect_groups 分组 + meta 字段）。"""
    rows = []
    for row_idx in range(len(card.ceffects)):
        groups = []
        for m, atoms in iter_effect_groups(card, row_idx):
            groups.append({
                'effect_id': m.id,
                'atoms': [a.type for a in atoms],
                'atom_effect_ids': [a.effect_id for a in atoms],
                'atom_seqs': [a.seq for a in atoms],
                'trigger': m.trigger_condition.name if m.trigger_condition else None,
                'spell_speed': m.spell_speed,
                'is_mandatory': m.is_mandatory,
                'condition_text': m.condition_text,
                'cost_text': m.cost_text,
                'effect_text': m.effect_text,
                'costs': len(m.costs),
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
