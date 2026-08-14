#!/usr/bin/env python3
"""基线/对比脚本：采样卡片过全管线打分，输出 JSON 供 diff。用法:
  python _tmp_effects0_baseline.py capture > _tmp_effects0_before.json   # 改前
  python _tmp_effects0_baseline.py capture > _tmp_effects0_after.json    # 改后
  python _tmp_effects0_baseline.py diff _before _after
"""
import sys, os, io, json, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.aggregator.score_card import score_card
from scoring.aggregator.score_deck import score_deck

DB = CardDatabase('scorer/cards.cdb', 'strings.conf')

def load_card(cid):
    c = DB.get_card(cid)
    if c is not None:
        c.effects = segment_effects(c)
    return c

def capture():
    ids = [r[0] for r in DB.conn.execute('SELECT id FROM datas ORDER BY id')]
    random.seed(42)
    # 采样：全部含约束类声明原子的卡 + 随机补充到 ~1000
    sample_ids = set()
    for cid in ids:
        c = DB.get_card(cid)
        if c is None: continue
        if hasattr(c, 'declaration_atoms'):
            _da = c.declaration_atoms
        elif c.effects and c.effects[0].id == 0:
            _da = c.effects[0].atoms
        else:
            _da = []
        if any(a.type in ('CANNOT_NORMAL_SUMMON','CANNOT_SPECIAL_SUMMON','FIELD_SLOT_LIMIT',
                          'RITUAL_SPELL_REQUIRED','TREATED_AS_NAME','CONDITIONAL_SELF_DESTRUCT',
                          'SUMMON_FREQUENCY_RESTRICTION','EQUIPMENT_CAP') for a in _da):
            sample_ids.add(cid)
    random.shuffle(ids)
    for cid in ids:
        if len(sample_ids) >= 1000: break
        sample_ids.add(cid)
    sample_ids = list(sample_ids)[:1000]

    # 参考卡组（固定，供 per-card score_card 上下文）
    ref_cids = [r[0] for r in DB.conn.execute('SELECT id FROM datas WHERE (type & 0x1) != 0 ORDER BY id LIMIT 40')]
    ref_deck = [load_card(x) for x in ref_cids if load_card(x) is not None]

    per_card = {}
    for cid in sample_ids:
        c = load_card(cid)
        if c is None: continue
        try:
            r = score_card(c, ref_deck)
            per_card[c.name] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()}
        except Exception as e:
            per_card[c.name] = {'ERROR': f'{type(e).__name__}: {e}'}

    # 3 副随机卡组
    decks = {}
    for di in range(3):
        d = [load_card(x) for x in random.sample(ids, 40) if load_card(x) is not None]
        d = d[:40]
        try:
            r = score_deck(d)
            decks[f'deck{di}'] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()}
        except Exception as e:
            decks[f'deck{di}'] = {'ERROR': f'{type(e).__name__}: {e}'}

    print(json.dumps({'per_card': per_card, 'decks': decks}, ensure_ascii=False))

def diff(a_path, b_path):
    a = json.load(open(a_path, encoding='utf-8'))
    b = json.load(open(b_path, encoding='utf-8'))
    diffs = 0
    for name, av in a['per_card'].items():
        bv = b['per_card'].get(name)
        if bv is None:
            print(f'CARD {name}: missing in after'); diffs += 1; continue
        for k, v in av.items():
            if k == 'ERROR': continue
            bval = bv.get(k)
            if isinstance(v, float) and isinstance(bval, (int, float)):
                if abs(v - bval) > 1e-9:
                    print(f'CARD {name} {k}: {v} -> {bval}'); diffs += 1
            elif v != bval:
                print(f'CARD {name} {k}: {v} -> {bval}'); diffs += 1
    for dk, dv in a['decks'].items():
        bdv = b['decks'].get(dk)
        if bdv is None:
            print(f'{dk}: missing in after'); diffs += 1; continue
        for k, v in dv.items():
            if k == 'ERROR': continue
            bval = bdv.get(k)
            if isinstance(v, float) and isinstance(bval, (int, float)):
                if abs(v - bval) > 1e-9:
                    print(f'{dk} {k}: {v} -> {bval}'); diffs += 1
            elif v != bval:
                print(f'{dk} {k}: {v} -> {bval}'); diffs += 1
    print(f'DIFFS: {diffs}')

if __name__ == '__main__':
    if sys.argv[1] == 'capture':
        capture()
    else:
        diff(sys.argv[1], sys.argv[2])
