"""审计：ICP 打分是否识别卡片的所有原子（采样 + 计时）。
判定逻辑与 scorer/scoring/icp/_effect_icp_atoms.py::_accumulate_atoms_icp 逐行一致。
直接 SQL LIMIT 采样，避免 get_all_cards 全量构建。
"""
import os, sys, collections, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
_root = os.path.dirname(os.path.abspath(__file__))
os.chdir(_root)
sys.path.insert(0, os.path.join(_root, "scorer"))

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from probability_tables import ATOM_BASE_VALUES
from model.card import ROW_MAIN, ROW_PENDULUM

N = int(sys.argv[1]) if len(sys.argv) > 1 else 2500

db = CardDatabase("cards.cdb", "strings.conf")
cur = db.conn.execute(f"SELECT id FROM datas ORDER BY id LIMIT {N}")
ids = [r[0] for r in cur]
print(f"采样 {len(ids)} 张", flush=True)

rec_total = 0; fallback_saved = 0; skip_mult_total = 0; skip_zero_total = 0; trigger_meta_total = 0
skip_zero_by_type = collections.Counter(); card_with_skip = 0
t0 = time.time()

for i, cid in enumerate(ids):
    card = db.get_card(cid)
    if card is None:
        continue
    card.ceffects = segment_effects(card)
    has_skip = False
    for row in (ROW_MAIN, ROW_PENDULUM):
        for eff in card.ceffects[row]:
            for a in eff.atoms:
                if a.is_multiplier:
                    skip_mult_total += 1
                    continue
                base = a.base_value
                if base == 0.0 and a.type in ATOM_BASE_VALUES:
                    base = ATOM_BASE_VALUES[a.type]
                    if base != 0.0:
                        fallback_saved += 1
                if base != 0.0:
                    rec_total += 1
                    continue
                skip_zero_total += 1
                if a.type.startswith("TRIGGER_"):
                    trigger_meta_total += 1
                else:
                    skip_zero_by_type[a.type] += 1
                    has_skip = True
    if has_skip:
        card_with_skip += 1
    if (i + 1) % 500 == 0:
        print(f"  ... {i+1} 张 / {time.time()-t0:.0f}s", flush=True)

atom_count = rec_total + fallback_saved + skip_mult_total + skip_zero_total
print(f"\n耗时 {time.time()-t0:.0f}s")
print(f"原子总数: {atom_count}")
print(f"  识别并计分 (base 最终≠0):               {rec_total} ({rec_total/atom_count:.1%})")
print(f"  回退 catalog 值救回 (base=0→catalog≠0): {fallback_saved} ({fallback_saved/atom_count:.1%})")
print(f"  乘数原子跳过加法 (is_multiplier):        {skip_mult_total} ({skip_mult_total/atom_count:.1%})")
print(f"  未识别被跳过 (base=0):                  {skip_zero_total} ({skip_zero_total/atom_count:.1%})")
print(f"    其中 TRIGGER_* 元数据原子(设计不进加法): {trigger_meta_total}")
print(f"    其中非TRIGGER的真实效果原子:            {skip_zero_total - trigger_meta_total}")
print(f"  含非TRIGGER未识别原子的卡数: {card_with_skip}")
print(f"\n非TRIGGER未识别原子类型分布:")
for t, c in skip_zero_by_type.most_common(60):
    print(f"  {t:<45} {c}")
