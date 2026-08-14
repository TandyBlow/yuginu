#!/usr/bin/env python3
"""核实:USE_RESTRICTION 效果上的 self_lock 类型分布 + 是否与 _use_restriction_penalty 双计。

背景:前面发现 111 个 UR 效果全部有 atoms、22 个有 self_lock——推翻"全走合成路径"。
这里列出 UR 效果的 self_lock 类型,并逐个算两个惩罚是否在同一条限制上重复。
"""
import sys, os, io, re
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from model.card import get_trigger_condition, TriggerCondition, ROW_MAIN
from scoring.icp._restriction import _use_restriction_penalty
from scoring.icp._self_lock import _apply_self_lock_penalty
from probability_tables import SELF_LOCK_PENALTIES, DURATION_MODIFIERS, TIMING_MODIFIERS

db = CardDatabase(os.path.join(BASE, 'cards.cdb'), os.path.join(BASE, 'strings.conf'))

# rules_cardtype.py _rule_use_restriction 的触发正则 + pattern147
UR_PATS = re.compile(
    r'不能作为.{0,10}(?:素材|召唤)'
    r'|不能当作.{0,10}(?:素材|召唤)'
    r'|不能用[^，。\n]{0,40}为素材[^，。\n]{0,100}(?:特殊召唤|融合|同调|超量|XYZ|链接|连接)'
    r'|作为.{0,15}(?:同调|融合|超量|链接|连接|XYZ)素材.{0,30}不能使用'
    r'|(?:作为.{0,20}素材|不能作为.{0,20}素材).{0,30}不是.{0,20}(?:不能使用|不能.{0,10}召唤)'
    r'|不是.{0,20}(?:昆虫族|龙族|魔法师族|战士族|机械族|不死族|水族|炎族|岩石族|鸟兽族|植物族|雷族|兽族|兽战士族|恐龙族|鱼族|海龙族|爬虫类族|念动力族|幻神兽族|创造神族|幻龙族|电子界族|幻想魔族).{0,10}(?:超量|同调|融合|链接|连接|XYZ).{0,10}不能使用'
)
LOCK147 = re.compile(r'这张卡不能作为.{0,6}素材')

rows = db.conn.execute("SELECT d.id, t.desc FROM datas d LEFT JOIN texts t ON d.id=t.id").fetchall()
cands = [(cid, d) for cid, d in rows if d and (UR_PATS.search(d) or LOCK147.search(d))]
print(f"候选卡数: {len(cands)}")

from collections import Counter
locktype_cnt = Counter()
ur_eff_cnt = 0
ur_with_lock = 0
ur_with_147lock = 0      # UR 效果带 LOCK_USE_AS_MATERIAL_RESTRICTION
ur_only_norm_parse = 0   # UR 效果走正常解析(带atoms)
samples = []

for cid, desc in cands:
    card = db.get_card(cid)
    if card is None:
        continue
    card.ceffects = segment_effects(card)
    for e in card.ceffects[ROW_MAIN]:
        if get_trigger_condition(e) != TriggerCondition.USE_RESTRICTION:
            continue
        ur_eff_cnt += 1
        if e.atoms:
            ur_only_norm_parse += 1
        locks = [l.lock_type for l in e.self_lock]
        if locks:
            ur_with_lock += 1
            for lt in locks:
                locktype_cnt[lt] += 1
        if any(l.lock_type == 'LOCK_USE_AS_MATERIAL_RESTRICTION' for l in e.self_lock):
            ur_with_147lock += 1
            if len(samples) < 10:
                samples.append((card.cname, (e.effect_text or e.condition_text), [l.lock_type for l in e.self_lock]))

print(f"UR效果总数: {ur_eff_cnt}")
print(f"  带atoms(走正常解析): {ur_only_norm_parse}")
print(f"  带self_lock: {ur_with_lock}")
print(f"  带 LOCK_USE_AS_MATERIAL_RESTRICTION: {ur_with_147lock}")
print(f"\nUR效果上的 self_lock 类型分布:")
for lt, n in locktype_cnt.most_common():
    print(f"  {lt}: {n}")

print(f"\n=== 带 LOCK_USE_AS_MATERIAL_RESTRICTION 的 UR 效果样本 ===")
for name, txt, locks in samples:
    print(f"\n--- {name}")
    print(f"  文本: {txt[:90]}")
    print(f"  锁: {locks}")

# 若存在,算同效果双计金额
if ur_with_147lock:
    print(f"\n=== 双计金额 ===")
    for cid, desc in cands:
        card = db.get_card(cid)
        if card is None:
            continue
        card.ceffects = segment_effects(card)
        for e in card.ceffects[ROW_MAIN]:
            if get_trigger_condition(e) != TriggerCondition.USE_RESTRICTION:
                continue
            if any(l.lock_type == 'LOCK_USE_AS_MATERIAL_RESTRICTION' for l in e.self_lock):
                ur_pen = 0.0
                for e2 in card.ceffects[ROW_MAIN]:
                    if get_trigger_condition(e2) == TriggerCondition.USE_RESTRICTION:
                        text = e2.effect_text
                        forbidden = sum(1 for kw in ['同调素材','融合素材','超量素材','链接素材','XYZ素材','同调召唤','融合召唤','超量召唤','链接召唤','连接召唤'] if kw in text)
                        base = 0.5 + 0.2 * max(forbidden, 1)
                        ur_pen -= base * 0.5  # conflict=0.5 (无deck默认)
                lock_contrib = 0.0
                for l in e.self_lock:
                    if l.lock_type == 'LOCK_USE_AS_MATERIAL_RESTRICTION':
                        base = SELF_LOCK_PENALTIES.get(l.lock_type, -0.5)
                        dmod = DURATION_MODIFIERS.get(l.duration, 1.0)
                        tmod = TIMING_MODIFIERS.get(l.timing, 1.0)
                        smod = 1.0 if l.scope == 'DECK_WIDE' else (0.65 if l.scope == 'BOTH_PLAYERS' else 0.5)
                        lock_contrib += base * dmod * tmod * smod
                print(f"[{card.cname}] UR惩罚≈{ur_pen:.3f} | self_lock贡献≈{lock_contrib:.3f} | 全卡self_lock={_apply_self_lock_penalty(card):.3f}")
