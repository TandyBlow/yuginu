#!/usr/bin/env python3
"""
precompute_all_cards.py — 一次性预计算全卡池效果解析 + 独立ICP + 关键属性
生成 precomputed_cards.pkl，后续任意搜索直接加载，无需重复解析
"""

import sys
import os
import pickle
import time
import io

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase, determine_monster_type, TYPE_TUNER
from parser.text_parser import segment_card
from model.card import declaration_names
from scoring.icp import calculate_icp


def precompute_all(cdb_path: str, strings_path: str, output_path: str):
    """一劳永逸：解析全卡池 + 计算独立ICP → 保存为pickle"""

    print("=" * 60)
    print("全卡池预计算")
    print("=" * 60)

    # 1. 加载数据库
    print("\n[1/4] 加载数据库...")
    t0 = time.time()
    db = CardDatabase(cdb_path, strings_path)
    t1 = time.time()
    print(f"  完成 ({t1 - t0:.1f}s)")

    # 2. 获取全部卡片
    print("\n[2/4] 获取全部卡片ID...")
    t0 = time.time()
    all_ids = []
    cur = db.conn.execute("SELECT id FROM datas ORDER BY id")
    for row in cur:
        all_ids.append(row[0])
    total = len(all_ids)
    print(f"  共 {total} 张卡片")
    t1 = time.time()
    print(f"  完成 ({t1 - t0:.1f}s)")

    # 3. 解析效果文本 + 计算ICP
    print(f"\n[3/4] 解析效果文本 + 计算独立ICP（共 {total} 张）...")
    print(f"  预计耗时: ~{total * 0.29:.0f}s (~{total * 0.29 / 60:.1f}分钟)")
    
    precomputed = {}
    t_start = time.time()
    errors = 0
    
    for i, cid in enumerate(all_ids):
        try:
            card = db.get_card(cid)
            if card is None:
                continue
            
            # 解析效果文本（这是最耗时的部分）
            card.effects = segment_card(card)
            
            # 计算独立ICP（无deck上下文，作为单卡强度的基准估计）
            # 用空list而不是None，避免某些内部检查报错
            try:
                icp = calculate_icp(card, deck=[])
            except Exception:
                icp = 0.0
            
            # 提取关键属性（不需要保存完整Card对象来节省空间）
            precomputed[cid] = {
                'name': card.name,
                'card_type': card.card_type_name,
                'monster_type': determine_monster_type(card.card_type) or '',
                'attribute': card.attribute,
                'race': card.race,
                'level': card.level,
                'rank': card.rank,
                'link_rating': card.link_rating,
                'atk': card.atk,
                'def': card.def_value,
                'pendulum_scale': card.pendulum_scale,
                'archetypes': list(card.archetypes),
                'named_references': list(declaration_names(card, "NAME_REFERENCE")),
                'field_references': list(declaration_names(card, "FIELD_REFERENCE")),
                'is_tuner': bool(card.card_type & TYPE_TUNER),
                'icp_standalone': round(icp, 2),
                
                # 效果摘要（不保存完整Effect对象，太庞大）
                'effect_count': len(card.effects),
                'effect_trigger_types': list(set(
                    e.trigger_condition.name for e in card.effects
                    if hasattr(e.trigger_condition, 'name')
                )),
                'effect_atom_types': list(set(
                    a.type for e in card.effects for a in e.atoms if a.type
                )),
                'total_atom_value': round(sum(
                    abs(a.base_value) for e in card.effects
                    for a in e.atoms if a.base_value != 0.0
                ), 2),
                'has_negate': any(
                    a.type and a.type.startswith('NEGATE')
                    for e in card.effects for a in e.atoms
                ),
                'has_removal': any(
                    a.type in ('DESTROY', 'BANISH', 'BANISH_FACEDOWN', 'SPIN', 'BOUNCE',
                               'TRIBUTE', 'SEND_TO_GY', 'DESTROY_MASS', 'BOUNCE_MASS')
                    for e in card.effects for a in e.atoms
                ),
                'has_search': any(
                    a.type and (a.type.startswith('SEARCH') or a.type == 'SELECT_ADD_TO_HAND')
                    for e in card.effects for a in e.atoms
                ),
                'has_ss_self': any(
                    a.type and 'SS_SELF' in a.type
                    for e in card.effects for a in e.atoms
                ),
                'has_ss_from_deck': any(
                    a.type == 'SS_FROM_DECK'
                    for e in card.effects for a in e.atoms
                ),
                'spell_speed': max((e.spell_speed for e in card.effects), default=0),
                'is_quick_effect': any(e.is_quick_effect for e in card.effects),
            }
            
            # 同时保存完整Card对象（用于需要完整数据的场景）
            precomputed[cid]['_card'] = card
            
        except Exception as e:
            errors += 1
            if errors <= 5:
                print(f"  警告: 卡片 {cid} 处理失败: {e}")
            continue
        
        # 进度显示
        if (i + 1) % 500 == 0:
            elapsed = time.time() - t_start
            eta = elapsed / (i + 1) * (total - i - 1)
            print(f"  进度: {i+1}/{total} ({elapsed:.0f}s, ETA {eta:.0f}s)")
    
    t2 = time.time()
    print(f"  完成! 耗时 {t2 - t_start:.1f}s ({t2 - t_start:.1f}分)")
    print(f"  成功: {len(precomputed)}, 失败: {errors}")
    
    # 4. 保存
    print(f"\n[4/4] 保存到 {output_path}...")
    t0 = time.time()
    
    # 分离存储：摘要信息(pkl) + 完整Card对象(pkl)
    # 摘要信息：快速加载用于筛选/遗传算法
    summary = {}
    full_cards = {}
    for cid, data in precomputed.items():
        card_obj = data.pop('_card')
        summary[cid] = data
        full_cards[cid] = card_obj
    
    # 保存摘要
    summary_path = output_path.replace('.pkl', '_summary.pkl')
    with open(summary_path, 'wb') as f:
        pickle.dump(summary, f, protocol=pickle.HIGHEST_PROTOCOL)
    summary_size = os.path.getsize(summary_path) / 1024 / 1024
    print(f"  摘要: {summary_path} ({summary_size:.1f} MB)")
    
    # 保存完整Card对象
    cards_path = output_path.replace('.pkl', '_cards.pkl')
    with open(cards_path, 'wb') as f:
        pickle.dump(full_cards, f, protocol=pickle.HIGHEST_PROTOCOL)
    cards_size = os.path.getsize(cards_path) / 1024 / 1024
    print(f"  完整卡片: {cards_path} ({cards_size:.1f} MB)")
    
    t1 = time.time()
    print(f"  保存完成 ({t1 - t0:.1f}s)")
    
    total_time = time.time() - t_start - (t2 - t_start) + (t2 - t1)  # approximate total
    print(f"\n{'='*60}")
    print(f"全部完成!")
    print(f"{'='*60}")
    
    # 统计信息
    print(f"\n--- 卡片统计 ---")
    types = {}
    for cid, data in summary.items():
        ct = data['card_type']
        types[ct] = types.get(ct, 0) + 1
    for ct, cnt in sorted(types.items()):
        print(f"  {ct}: {cnt}")
    
    # ICP分布
    icp_vals = [d['icp_standalone'] for d in summary.values()]
    icp_vals.sort(reverse=True)
    print(f"\n--- ICP分布 ---")
    print(f"  Top 10 ICP:")
    top10 = sorted(summary.items(), key=lambda x: x[1]['icp_standalone'], reverse=True)[:10]
    for cid, data in top10:
        print(f"    {data['name']}: ICP={data['icp_standalone']}")
    
    # 效果原子类型统计
    atom_counts = {}
    for data in summary.values():
        for at in data['effect_atom_types']:
            if at:
                atom_counts[at] = atom_counts.get(at, 0) + 1
    print(f"\n--- 最常见原子类型 (Top 20) ---")
    for at, cnt in sorted(atom_counts.items(), key=lambda x: -x[1])[:20]:
        print(f"  {at}: {cnt}")
    
    return summary, full_cards


if __name__ == '__main__':
    cdb_path = os.path.join(os.path.dirname(__file__), 'scorer', 'cards.cdb')
    strings_path = os.path.join(os.path.dirname(__file__), 'strings.conf')
    output_path = os.path.join(os.path.dirname(__file__), 'precomputed_cards.pkl')
    
    precompute_all(cdb_path, strings_path, output_path)
