#!/usr/bin/env python3
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from database.card_db import CardDatabase, TYPE_SPELL, TYPE_TRAP, TYPE_MONSTER
from parser.text_parser import segment_effects
from model.card import get_trigger_condition, ROW_MAIN
db = CardDatabase(os.path.join(BASE, 'cards.cdb'), os.path.join(BASE, 'strings.conf'))
SUMMON = ('SS_FROM_EXTRA_DECK','FUSION_SUMMON','SYNCHRO_SUMMON','XYZ_SUMMON','LINK_SUMMON')
SKIP = ('SUMMON_RULE','INHERENT_SUMMON','RITUAL_CONDITION')

names = ['融合','超融合','奇迹融合','融合之门','简易融合','置换融合','影依融合','升阶魔法','同调世界']
for nm in names:
    c = db.get_card_by_name(nm)
    if c is None:
        print(nm, ': 无此卡'); continue
    c.ceffects = segment_effects(c)
    found = False
    for e in c.ceffects[ROW_MAIN]:
        tc = get_trigger_condition(e).name if hasattr(get_trigger_condition(e),'name') else ''
        sm = [a.type for a in e.atoms if a.type in SUMMON]
        if sm:
            print(f'{nm}({c.cid}): tc={tc} summon_atoms={sm} skip={"是" if tc in SKIP else "否"}')
            found = True
    if not found:
        print(f'{nm}({c.cid}): 无召唤原子')
