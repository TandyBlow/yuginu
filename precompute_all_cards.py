#!/usr/bin/env python3
"""
precompute_all_cards.py — 全卡池预解析 + 独立ICP → precomputed_cards_cards.pkl

产物：dict[cid] → Card（ceffects 已解析、card.icp 已写回），GA 等消费方直接
pickle.load 使用，无需重复解析。2026-08-17 移植到当前模型：
  - segment_card 返回新卡对象（原 card.effects= 赋值写法作废）
  - calculate_icp 后写回 card.icp（原 scorer 无写回，card.icp 恒为默认值）
  - 删除零消费者的 summary 产物（precomputed_cards_summary.pkl 全库无读取方）
"""

import sys
import os
import pickle
import time
import io

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_card
from scoring.icp import calculate_icp


def precompute_all(cdb_path: str, strings_path: str, output_path: str):
    """全卡池解析 + 独立ICP → 保存为 pkl"""

    print("=" * 60)
    print("全卡池预计算")
    print("=" * 60)

    # 1. 加载数据库
    print("\n[1/3] 加载数据库...")
    t0 = time.time()
    db = CardDatabase(cdb_path, strings_path)
    print(f"  完成 ({time.time() - t0:.1f}s)")

    # 2. 获取全部卡片ID
    print("\n[2/3] 获取全部卡片ID...")
    t0 = time.time()
    all_ids = [row[0] for row in db.conn.execute("SELECT id FROM datas ORDER BY id")]
    total = len(all_ids)
    print(f"  共 {total} 张卡 ({time.time() - t0:.1f}s)")

    # 3. 解析效果文本 + 计算独立ICP
    print(f"\n[3/3] 解析效果文本 + 计算独立ICP（共 {total} 张）...")
    print(f"  预计耗时: ~{total * 0.29:.0f}s (~{total * 0.29 / 60:.1f}分钟)")

    precomputed = {}
    t_start = time.time()
    errors = 0

    for i, cid in enumerate(all_ids):
        try:
            card = db.get_card(cid)
            if card is None:
                continue
            # 解析效果文本（最耗时部分）；segment_card 返回解析后的新卡对象
            card = segment_card(card)
            # 独立ICP（无deck上下文，单卡强度基准）+ 写回 card.icp 供GA采样/loop bonus
            try:
                card.icp = calculate_icp(card, deck=[])
            except Exception:
                card.icp = 0.0
            precomputed[cid] = card
        except Exception as e:
            errors += 1
            if errors <= 5:
                print(f"  警告: 卡片 {cid} 处理失败: {e}")
            continue

        if (i + 1) % 500 == 0:
            elapsed = time.time() - t_start
            eta = elapsed / (i + 1) * (total - i - 1)
            print(f"  进度: {i+1}/{total} ({elapsed:.0f}s, ETA {eta:.0f}s)", flush=True)

    t2 = time.time()
    print(f"  完成! 解析+ICP 耗时 {t2 - t_start:.1f}s ({t2 - t_start:.1f}分)")
    print(f"  成功: {len(precomputed)}, 失败: {errors}")

    # 4. 保存完整Card对象
    print(f"\n[4/4] 保存到 {output_path}...")
    t0 = time.time()
    with open(output_path, 'wb') as f:
        pickle.dump(precomputed, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"  完成 ({time.time() - t0:.1f}s), {os.path.getsize(output_path)/1024/1024:.1f} MB")

    total_time = time.time() - t_start
    print(f"\n{'='*60}")
    print(f"全部完成! 总耗时 {total_time:.1f}s ({total_time/60:.1f}分)")
    print(f"{'='*60}")
    return precomputed


if __name__ == '__main__':
    base = os.path.dirname(os.path.abspath(__file__))
    cdb_path = os.path.join(base, 'scorer', 'cards.cdb')
    strings_path = os.path.join(base, 'strings.conf')
    output_path = os.path.join(base, 'precomputed_cards_cards.pkl')
    precompute_all(cdb_path, strings_path, output_path)
