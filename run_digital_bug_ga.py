#!/usr/bin/env python3
"""
run_digital_bug_ga.py — 电子光虫卡组遗传算法搜索

约束：
  1. 符合 MD 2026.07 禁卡表
  2. 必须包含指定电子光虫卡（最少数量），最多数量由禁卡表决定
  3. 仅允许使用 SR/R/N 稀有度的卡 + 指定的电子光虫卡
"""

import sys, os, json, sqlite3, pickle, time, subprocess, io

# 修复 Windows GBK 编码
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
from model.card import Card
from database.card_db import determine_monster_type

# ============================================================
# 1. 加载预解析卡片
# ============================================================
print("加载预解析卡片...")
with open(os.path.join(BASE, 'precomputed_cards_cards.pkl'), 'rb') as f:
    all_cards: dict[int, Card] = pickle.load(f)
print(f"  {len(all_cards)} 张卡")

# ============================================================
# 2. 加载禁卡表
# ============================================================
print("加载禁卡表...")
with open(os.path.join(BASE, 'banlists', 'md_2026_07.json'), 'r') as f:
    banlist = json.load(f)

# 卡名 → 最大允许数量
card_max_by_name: dict[str, int] = {}
for name in banlist['forbidden']:
    card_max_by_name[name] = 0
for name in banlist.get('limited', []):
    card_max_by_name[name] = 1
for name in banlist.get('semi_limited', []):
    card_max_by_name[name] = 2

# card_id → 最大允许数量
card_max_copies: dict[int, int] = {}
for cid, card in all_cards.items():
    mx = card_max_by_name.get(card.cname, 3)
    if mx == 0:
        card_max_copies[cid] = 0  # 禁止
    else:
        card_max_copies[cid] = mx

print(f"  禁止: {len(banlist['forbidden'])} 张")
print(f"  限制1: {len(banlist.get('limited',[]))} 张")
print(f"  准限制2: {len(banlist.get('semi_limited',[]))} 张")

# ============================================================
# 3. 加载稀有度
# ============================================================
print("加载稀有度数据...")
conn = sqlite3.connect(os.path.join(BASE, 'scorer', 'cards.cdb'))
cur = conn.execute('SELECT card_id, rarity FROM md_rarity')
card_rarity: dict[int, str] = {}
for cid, rarity in cur:
    card_rarity[cid] = rarity
conn.close()
print(f"  {len(card_rarity)} 张卡有稀有度数据")

# ============================================================
# 4. 电子光虫卡
# ============================================================
REQUIRED = [
    ("电子光虫-电容茧", 2),
    ("电子光虫-比特蜈蚣", 1),
    ("电子光虫-焊料织网蛛", 1),
    ("电子光虫-LED瓢虫", 1),
    ("电子光虫-电阻水黾", 3),
    ("光虫信号", 1),
    ("光虫基盘", 1),
    ("光虫异变", 1),
    ("电子光虫-总线独角仙", 1),
    ("电子光虫-核心菜粉蝶", 1),
    ("电子光虫-散热器蜣螂", 1),
]

print("\n电子光虫卡:")
fixed_main: list[int] = []
fixed_extra: list[int] = []
not_found = []

for name, min_count in REQUIRED:
    card = None
    for cid, c in all_cards.items():
        if c.cname == name:
            card = c; break
    if not card:
        not_found.append(name); continue

    is_extra = determine_monster_type(card.ctype) in ('FUSION', 'SYNCHRO', 'XYZ', 'LINK')
    max_by_ban = card_max_copies.get(card.cid, 3)
    actual = min(min_count, max_by_ban)
    if max_by_ban == 0:
        print(f"  ✗ {name} 被禁止!")
    else:
        for _ in range(actual):
            if is_extra: fixed_extra.append(card.cid)
            else: fixed_main.append(card.cid)
        rarity = card_rarity.get(card.cid, '?')
        print(f"  ✓ {name} ×{actual} (禁卡表最多{max_by_ban}) [{rarity}]")

if not_found:
    print(f"未找到: {not_found}"); sys.exit(1)

digital_bug_ids = set(fixed_main + fixed_extra)

# ============================================================
# 5. 构建允许的卡池
# ============================================================
ALLOWED_RARITIES = {'SR', 'R', 'N'}

main_pool: list[Card] = []
extra_pool: list[Card] = []

for cid, card in all_cards.items():
    if cid in digital_bug_ids:
        continue  # 固定卡不在池中
    if card_max_copies.get(cid, 3) == 0:
        continue  # 禁止卡

    rarity = card_rarity.get(cid, 'UR')
    if rarity not in ALLOWED_RARITIES:
        continue  # 不是 SR/R/N 也没有稀有度数据

    is_extra = determine_monster_type(card.ctype) in ('FUSION', 'SYNCHRO', 'XYZ', 'LINK')
    if is_extra:
        extra_pool.append(card)
    else:
        main_pool.append(card)

# 去重
seen = set()
main_pool = [c for c in main_pool if not (c.cid in seen or seen.add(c.cid))]
seen = set()
extra_pool = [c for c in extra_pool if not (c.cid in seen or seen.add(c.cid))]

print(f"\n卡池:")
print(f"  主卡组候选: {len(main_pool)} 张")
print(f"  额外卡组候选: {len(extra_pool)} 张")
print(f"  固定主卡: {len(fixed_main)} 槽")
print(f"  固定额外: {len(fixed_extra)} 槽")
print(f"  还需填充主卡: {40 - len(fixed_main)} 槽")
print(f"  还需填充额外: {15 - len(fixed_extra)} 槽")

# ============================================================
# 6. 保存池文件
# ============================================================
pool_data = {
    'main_pool': main_pool,
    'extra_pool': extra_pool,
    'card_max_copies': card_max_copies,
}
pool_path = os.path.join(BASE, 'digital_bug_pool.pkl')
with open(pool_path, 'wb') as f:
    pickle.dump(pool_data, f)
print(f"\n卡池已保存: {pool_path}")

# ============================================================
# 7. 检查固定卡是否超出卡组容量
# ============================================================
if len(fixed_main) > 40:
    print(f"错误: 固定主卡 {len(fixed_main)} > 40!")
    sys.exit(1)
if len(fixed_extra) > 15:
    print(f"错误: 固定额外 {len(fixed_extra)} > 15!")
    sys.exit(1)

# ============================================================
# 8. 打印运行命令
# ============================================================
print(f"\n{'='*60}")
print("运行遗传算法（请复制以下命令手动执行）:")
print(f"{'='*60}")

cmd = [sys.executable, os.path.join(BASE, 'genetic_search_parallel.py'),
       *[str(x) for fid in fixed_main for x in ('--fixed', str(fid))],
       *[str(x) for fid in fixed_extra for x in ('--fixed-extra', str(fid))],
       '--main-size', '40', '--extra-size', '15',
       '--population', '200', '--generations', '200', '--elite', '10',
       '--mutation-rate', '0.5', '--replace-count', '2', '--candidate-pool', '80',
       '--workers', '0', '--pool-file', pool_path,
       '--ydk', 'digital_bug_best.ydk']

print(' '.join(cmd))
