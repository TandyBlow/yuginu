#!/usr/bin/env python3
"""验证 USE_RESTRICTION 惩罚从 ICP 挪进 ACC COND 后:
1. 新 _use_restriction_penalty(card, deck) 在带召唤原子的 deck 下非零、conflict>0
2. 惩罚进入 ACC (0.20 权重): monkeypatch acc 惩罚为0 → acc 变化 ≈ 0.20×|p|
3. 惩罚不再进 ICP: 重构旧 ICP(把 p 加回 raw) 应比新 ICP 低 p×scale
"""
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.acc import calculate_acc, _use_restriction_penalty
import scoring.acc._cond_main as cm
from scoring.icp import calculate_icp
from probability_tables import ICP_SCALE_FACTOR

db = CardDatabase(os.path.join(BASE, 'cards.cdb'), os.path.join(BASE, 'strings.conf'))

def load(cid):
    c = db.get_card(cid)
    c.ceffects = segment_effects(c)
    return c

# 1357146: "这张卡不能作为同调素材。" → USE_RESTRICTION
card = load(1357146)
print("卡:", card.cname, "id=", card.cid)

# deck: 融合魔法(IGNITION触发,非规则)→ 提供非零 conflict
test_ids = [1357146, 24094653, 48130397, 45906428, 44394295, 36742774, 33550694]
deck = []
for cid in test_ids:
    c = load(cid)
    deck.append(c)
# 打印每张 deck 卡的召唤原子数,确认有非零
for c in deck:
    n = sum(1 for e in c.ceffects[1] for a in e.atoms
            if a.type in ("SS_FROM_EXTRA_DECK","FUSION_SUMMON","SYNCHRO_SUMMON","XYZ_SUMMON","LINK_SUMMON"))
    print(f"  deck卡 [{c.cname}] 召唤原子数={n}")

p = _use_restriction_penalty(card, deck)
p_none = _use_restriction_penalty(card, None)
print(f"\n_use_restriction_penalty(card, deck)   = {p:.4f}")
print(f"_use_restriction_penalty(card, None)   = {p_none:.4f}")

# ---- 验证2: 惩罚进入 ACC (0.20 权重) ----
acc_with = calculate_acc(card, deck)
orig = cm._use_restriction_penalty
cm._use_restriction_penalty = lambda c, d: 0.0
acc_without = calculate_acc(card, deck)
cm._use_restriction_penalty = orig
expected_acc_delta = 0.20 * abs(p)
print(f"\nACC with penalty  = {acc_with}")
print(f"ACC without       = {acc_without}")
print(f"ACC delta         = {acc_without - acc_with:.4f} (期望≈0.20×|p|={expected_acc_delta:.4f})")

# ---- 验证3: 惩罚不再进 ICP (重构旧 ICP) ----
icp_new = calculate_icp(card, deck)
raw_new = icp_new / ICP_SCALE_FACTOR  # 若未 clamp
icp_old_est = min(max((raw_new + p) * ICP_SCALE_FACTOR, 0), 10)
print(f"\nICP new (无惩罚)  = {icp_new}")
print(f"ICP old 重构(加回p) = {icp_old_est:.4f}")
print(f"ICP delta         = {icp_new - icp_old_est:.4f} (期望≈-p×scale={-p*ICP_SCALE_FACTOR:.4f})")
print(f"ICP_SCALE_FACTOR  = {ICP_SCALE_FACTOR}")
