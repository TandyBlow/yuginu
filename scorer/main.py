from model.card import iter_effect_groups_full, get_trigger_condition

#!/usr/bin/env python3
"""
main.py — 游戏王卡片量化评分系统入口

用法:
    # 仅评自己的卡组（无对手卡组）
    python main.py --cdb cards.cdb --strings strings.conf --deck my_deck.ydk

    # 含对手卡组
    python main.py --cdb cards.cdb --strings strings.conf --deck my_deck.ydk \
                   --opponent opp1.ydk --opponent opp2.ydk

    # 用卡名列表直接评分
    python main.py --cdb cards.cdb --strings strings.conf \
                   --cards "青眼白龙,死者苏生,神之宣告"

    # JSON输出
    python main.py --cdb cards.cdb --strings strings.conf --deck my_deck.ydk --json
"""

import argparse
import json
import sys
import os
import io

# 修复Windows GBK编码问题
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# 确保项目根目录在path中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.card_db import CardDatabase, determine_monster_type
from parser.text_parser import segment_card
from scoring.aggregator import score_deck

from model.card import ROW_MAIN, ROW_PENDULUM


def parse_args():
    p = argparse.ArgumentParser(description="游戏王卡片量化评分系统")
    p.add_argument("--cdb", required=True, help="cards.cdb 路径")
    p.add_argument("--strings", required=True, help="strings.conf 路径")
    p.add_argument("--deck", help="己方卡组文件（YDK格式或每行一个卡号）")
    p.add_argument("--opponent", action="append", dest="opponents",
                   help="对手卡组文件（可多次指定）")
    p.add_argument("--cards", help="逗号分隔的卡名列表（用于快速测试）")
    p.add_argument("--json", action="store_true", help="JSON格式输出")
    p.add_argument("--verbose", "-v", action="store_true", help="显示详细解析信息")
    return p.parse_args()


def main():
    args = parse_args()
    
    # 加载数据库
    print(f"加载数据库: {args.cdb}")
    db = CardDatabase(args.cdb, args.strings)
    
    # 加载己方卡组
    if args.deck:
        print(f"加载己方卡组: {args.deck}")
        deck = db.load_deck(args.deck)
    elif args.cards:
        names = [n.strip() for n in args.cards.split(",")]
        print(f"卡名列表: {names}")
        deck = db.load_deck_by_names(names)
    else:
        print("错误：需要 --deck 或 --cards")
        sys.exit(1)
    
    print(f"成功加载 {len(deck)} 张卡")
    
    # 解析效果文本
    print("\n解析效果文本...")
    deck = [segment_card(c) for c in deck]  # 同时解析怪兽效果+灵摆效果（纯函数，返回新 Card）
    if args.verbose:
        for card in deck:
            mt = determine_monster_type(card.ctype)
            print(f"  {card.cname} ({card.card_type_name}/{mt or '-'})")
            print(f"    等级={card.clevel} ATK={card.catk} DEF={card.def_value}")
            print(f"    字段={card.carchetypes}")
            if card.cplevel:
                print(f"    灵摆刻度={card.cplevel}")
            for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
                tc = get_trigger_condition(full).name if get_trigger_condition(full) else "?"
                atoms_str = ", ".join(
                    f"{a.type}(v={a.base_value:.1f},q={a.quantity})"
                    for a in atoms
                ) or "无"
                print(f"    [E{full[0].effect_id}] {tc} | {atoms_str}")
            # P57-ARCH-1: 显示灵摆效果（ceffects 行2）
            for _, full, atoms in iter_effect_groups_full(card, ROW_PENDULUM):
                tc = get_trigger_condition(full).name if get_trigger_condition(full) else "?"
                atoms_str = ", ".join(
                    f"{a.type}(v={a.base_value:.1f},q={a.quantity})"
                    for a in atoms
                ) or "无"
                print(f"    [P{full[0].effect_id}] {tc} | {atoms_str}")
    
    # 加载对手卡组
    opponent_decks = []
    if args.opponents:
        for opp_path in args.opponents:
            print(f"\n加载对手卡组: {opp_path}")
            opp = db.load_deck(opp_path)
            print(f"  加载 {len(opp)} 张卡")
            # 解析对手效果文本
            opp = [segment_card(c) for c in opp]
            opponent_decks.append(opp)
    
    # 评分
    print("\n" + "=" * 60)
    print("开始评分...")
    print("=" * 60)
    
    result = score_deck(deck, opponent_decks if opponent_decks else None)
    
    if args.json:
        # JSON格式输出
        json_result = {
            "deck_total": result["deck_total"],
            "card_count": result["card_count"],
            "averages": {
                "ICP": result["avg_D1"],
                "ACC": result["avg_D2"],
                "SYN": result["avg_D3"],
                "MAT": result["avg_D4"],
                "EFF": result["avg_D5"],
            },
            "role_distribution": result["role_distribution"],
            "cards": result["cards"],
        }
        # 移除不可序列化的ENUM
        for card in json_result["cards"]:
            if "roles" in card:
                card["roles"] = list(card["roles"])
            if "archetypes" in card:
                card["archetypes"] = list(card["archetypes"])
        
        print(json.dumps(json_result, ensure_ascii=False, indent=2))
    else:
        # 人类可读输出
        print(f"\n卡组总分: {result['deck_total']:.1f} / 100")
        print(f"卡片数量: {result['card_count']}")
        print(f"\n维度平均分:")
        print(f"  D1 ICP (单卡强度):  {result['avg_D1']:.1f} / 10")
        print(f"  D2 ACC (可出性):    {result['avg_D2']:.1f} / 10")
        print(f"  D3 SYN (本家协同):  {result['avg_D3']:.1f} / 10")
        print(f"  D4 MAT (对局相性):  {result['avg_D4']}")
        print(f"  D5 EFF (性价比):    {result['avg_D5']:.1f} / 10")
        
        # 角色分布
        if result["role_distribution"]:
            print(f"\n角色分布:")
            for role, count in sorted(result["role_distribution"].items(),
                                      key=lambda x: -x[1]):
                print(f"  {role}: {count}张")
        
        # 每张卡详情（按总分从高到低）
        print(f"\n{'='*80}")
        print(f"{'卡名':<20} {'总分':>6} {'ICP':>5} {'ACC':>5} {'SYN':>5} {'MAT':>5} {'EFF':>5} {'角色'}")
        print(f"{'-'*80}")
        for r in result["cards"]:
            mat_val = r.get('D4_MAT')
            if mat_val is None:
                mat_str = "  N/A"
            elif isinstance(mat_val, (int, float)):
                mat_str = f"{mat_val:>5.1f}"
            else:
                mat_str = f"{str(mat_val):>5}"
            roles_str = ", ".join(r["roles"][:3]) if r["roles"] else "-"
            print(f"{r['card_name']:<20} {r['total']:>6.1f} {r['D1_ICP']:>5.1f} "
                  f"{r['D2_ACC']:>5.1f} {r['D3_SYN']:>5.1f} {mat_str} "
                  f"{r['D5_EFF']:>5.1f} {roles_str}")


if __name__ == "__main__":
    main()
