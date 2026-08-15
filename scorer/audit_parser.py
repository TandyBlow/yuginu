from model.card import iter_effect_groups_full, get_trigger_condition

#!/usr/bin/env python3
"""
audit_parser.py — 全卡池解析质量审计
扫描所有卡片，按异常类型分类统计误解析/漏解析情况。
"""

import sys, io, re, sqlite3
from collections import defaultdict, Counter

sys.path.insert(0, '.')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_card

from model.card import TriggerCondition as TC, ROW_MAIN
from database.card_db import TYPE_NORMAL

db = CardDatabase('cards.cdb', 'strings.conf')

# 获取所有卡片ID
conn = sqlite3.connect('cards.cdb')
all_ids = [row[0] for row in conn.execute("SELECT id FROM datas")]
conn.close()
print(f"卡池总数: {len(all_ids)} 张")

# ===== 异常分类统计 =====
anomalies = defaultdict(list)

for i, cid in enumerate(all_ids):
    card = db.get_card(cid)
    if not card or not card.cdesc.strip():
        continue
    if card.ctype & TYPE_NORMAL:
        continue  # 通常怪兽无效果文本

    try:
        parsed = segment_card(card)  # 行1=主要效果（2D，声明行不进审计）
    except Exception as e:
        anomalies["PARSE_ERROR"].append((card.cname, cid, str(e)))
        continue

    for _, full, atoms in iter_effect_groups_full(parsed, ROW_MAIN):
        m = full[0].declaration_payload if full and full[0].type == 'EFFECT_HEAD' else None
        tc_name = m.trigger_condition.name if m and m.trigger_condition else "None"
        atom_types = [a.type for a in atoms] if atoms else []
        cost_types = [c.type for c in m.costs] if m and m.costs else []
        has_caidong = '才能发动' in (m.effect_text if m else '')

        # --- A: tc=UNKNOWN 但有原子 ---
        if tc_name == "UNKNOWN" and atom_types:
            anomalies["A_UNKNOWN_WITH_ATOMS"].append(
                (card.cname, cid, tc_name, atom_types, m.effect_text[:120])
            )

        # --- B: tc=UNKNOWN 但有cost ---
        if tc_name == "UNKNOWN" and cost_types:
            anomalies["B_UNKNOWN_WITH_COSTS"].append(
                (card.cname, cid, tc_name, cost_types, m.effect_text[:120])
            )

        # --- C: 阶段触发 + 才能发动（应为IGNITION） ---
        if tc_name in ("ON_END_PHASE", "ON_STANDBY_PHASE") and has_caidong:
            anomalies["C_PHASE_TRIGGER_WITH_CAIDONG"].append(
                (card.cname, cid, tc_name, atom_types, m.effect_text[:120])
            )

        # --- D: tc=ON_OTHER_CARD_ACTIVATE 但可疑 ---
        if tc_name == "ON_OTHER_CARD_ACTIVATE":
            # 检查是否真的是对手行为触发（可能有误判）
            text = m.effect_text
            opponent_action = re.search(
                r'对方(?:把|怪兽|魔法|陷阱|卡|从|在|的效果|手卡).{0,15}(?:发动|召唤|特殊召唤)',
                text
            )
            if not opponent_action:
                anomalies["D_OTHER_CARD_ACTIVATE_SUSPECT"].append(
                    (card.cname, cid, tc_name, atom_types, m.effect_text[:120])
                )

        # --- E: 有效果文本但0原子 ---
        if not atom_types and not cost_types and tc_name not in (
            "RITUAL_CONDITION", "SUMMON_RULE", "PASSIVE", "PASSIVE_SUBSTITUTE",
            "AUTO_APPLY_ON_SUMMON", "USE_RESTRICTION", "USE_FACILITATION",
            "NAME_TREATED_AS_ARCHETYPE", "NAME_TREATED_AS_SPECIFIC_CARD",
            "AUTO_APPLY_FLAG_THEN_TRIGGER",
        ):
            # 检查文本里是否有明显的效果关键词
            obvious_effect_keywords = [
                '特殊召唤', '破坏', '除外', '加入手卡', '抽', '无效',
                '攻击力', '守备力', '控制权', '送去墓地', '回到', '解放',
                '指示物', 'token', '衍生物', '不能', '得到', '给予',
            ]
            if any(kw in m.effect_text for kw in obvious_effect_keywords):
                anomalies["E_ZERO_ATOMS_WITH_KEYWORDS"].append(
                    (card.cname, cid, tc_name, m.effect_text[:120])
                )

        # --- F: NEGATE 原子但 tc 不像无效系 ---
        negate_atoms = [a for a in atom_types if a and a.startswith("NEGATE")]
        passive_tc = tc_name in (
            "ON_DESTROYED", "ON_SENT_TO_GY", "ON_BANISHED", "ON_TRIBUTED",
            "ON_LEAVE_FIELD", "ON_BATTLE_DESTROYED", "ON_EFFECT_DESTROYED",
            "PASSIVE", "PASSIVE_SUBSTITUTE",
        )
        if negate_atoms and passive_tc:
            anomalies["F_NEGATE_ON_PASSIVE"].append(
                (card.cname, cid, tc_name, negate_atoms, m.effect_text[:120])
            )

        # --- G: SS原子但 tc 是被动触发 ---
        ss_atoms = [a for a in atom_types if a and (a.startswith("SS_") or "SUMMON" in a)]
        if ss_atoms and tc_name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_BANISHED",
                                      "ON_TRIBUTED", "ON_BATTLE_DESTROYED"):
            # 遗言系：被动触发+SS是正常的，不报警
            pass

    if (i + 1) % 2000 == 0:
        print(f"  已扫描 {i+1}/{len(all_ids)} ...")


# ===== 输出报告 =====
print(f"\n{'='*70}")
print(f"解析质量审计报告")
print(f"{'='*70}")

total_cards_with_effects = sum(1 for cid in all_ids
                                if (c := db.get_card(cid))
                                and c.cdesc.strip()
                                and not (c.ctype & TYPE_NORMAL))

total_anomaly_cards = len(set(
    cid for k, v in anomalies.items() for _, cid, *_ in v
))

category_labels = {
    "A_UNKNOWN_WITH_ATOMS": "A. tc=UNKNOWN 但有原子（漏判触发条件）",
    "B_UNKNOWN_WITH_COSTS": "B. tc=UNKNOWN 但有cost（漏判触发条件）",
    "C_PHASE_TRIGGER_WITH_CAIDONG": 'C. 阶段触发 + "才能发动"（应为IGNITION）',
    "D_OTHER_CARD_ACTIVATE_SUSPECT": "D. ON_OTHER_CARD_ACTIVATE 可疑（可能误判）",
    "E_ZERO_ATOMS_WITH_KEYWORDS": "E. 0原子但文本含效果关键词（漏提原子）",
    "F_NEGATE_ON_PASSIVE": "F. NEGATE原子+被动触发（可能误判NEGATE）",
    "PARSE_ERROR": "X. 解析异常（崩溃）",
}

print(f"\n有效果卡数: {total_cards_with_effects}")
print(f"有异常的卡数: {total_anomaly_cards}")
print(f"异常率: {total_anomaly_cards / max(total_cards_with_effects, 1) * 100:.1f}%")
print()

for cat, label in sorted(category_labels.items()):
    items = anomalies.get(cat, [])
    unique_cards = len(set(cid for _, cid, *_ in items))
    print(f"\n{'─'*70}")
    print(f"[{label}] — {len(items)}个效果 / {unique_cards}张卡")
    print(f"{'─'*70}")
    # 去重展示前10张
    shown = set()
    count = 0
    for item in items:
        name = item[0]
        cid = item[1]
        if cid in shown:
            continue
        shown.add(cid)
        count += 1
        if count <= 10:
            detail = item[2] if len(item) > 2 else ""
            snippet = item[-1][:100] if item[-1] else ""
            print(f"  [{cid}] {name}")
            print(f"       {detail} | {snippet}...")
    if unique_cards > 10:
        print(f"  ... 还有 {unique_cards - 10} 张卡")

# ===== 全局统计 =====
print(f"\n{'='*70}")
print("全局统计")
print(f"{'='*70}")

# tc分布
tc_counter = Counter()
atom_counter = Counter()
for cid in all_ids:
    card = db.get_card(cid)
    if not card or not card.cdesc.strip():
        continue
    if card.ctype & TYPE_NORMAL:
        continue
    try:
        for _, full, atoms in iter_effect_groups_full(segment_card(card), ROW_MAIN):  # 行1=主要效果（2D）
            tc_counter[get_trigger_condition(full).name if get_trigger_condition(full) else "None"] += 1
            for a in atoms:
                atom_counter[a.type] += 1
    except:
        pass

print(f"\n触发条件分布 (Top 15):")
for tc, count in tc_counter.most_common(15):
    pct = count / max(sum(tc_counter.values()), 1) * 100
    bar = "█" * int(pct / 2)
    print(f"  {tc:<35} {count:>6} ({pct:4.1f}%) {bar}")

print(f"\n原子类型分布 (Top 20):")
for at, count in atom_counter.most_common(20):
    print(f"  {at:<40} {count:>6}")

unknown_pct = tc_counter.get("UNKNOWN", 0) / max(sum(tc_counter.values()), 1) * 100
print(f"\nUNKNOWN触发条件占比: {unknown_pct:.1f}%")
print(f"（越低越好，理想<5%）")
