#!/usr/bin/env python3
"""核实:USE_RESTRICTION 素材限制是否被 lock_extractor + trigger_detector 双路径重复计入。

问题背景:
- icp/_core.py:92  `_use_restriction_penalty` 对 trigger==USE_RESTRICTION 的效果扣分
- icp/_core.py:150 `_apply_self_lock_penalty` 对 self_lock 含 LOCK_USE_AS_MATERIAL_RESTRICTION 的效果扣分
- lock_extractor/core.py:147 `这张卡不能作为.{0,6}素材` → LOCK_USE_AS_MATERIAL_RESTRICTION (无条件)
- trigger_detector/rules_cardtype.py:99 `(?:不能作为|不能当作).{0,10}(?:素材|召唤)` → USE_RESTRICTION
两条路径无互斥 → 同一条"不能作为素材"可能被扣两次。
"""
import sys, os, io, re, sqlite3
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from model.card import get_trigger_condition, TriggerCondition, ROW_MAIN, ROW_PENDULUM
from scoring.icp._restriction import _use_restriction_penalty
from scoring.icp._self_lock import _apply_self_lock_penalty
from probability_tables import SELF_LOCK_PENALTIES, DURATION_MODIFIERS, TIMING_MODIFIERS

DB = CardDatabase(os.path.join(BASE, 'cards.cdb'), os.path.join(BASE, 'strings.conf'))

# --- Phase 1: SQL 拿 id+desc ---
conn = DB.conn
rows = conn.execute("SELECT d.id, t.desc FROM datas d LEFT JOIN texts t ON d.id=t.id").fetchall()
print(f"全库卡数: {len(rows)}")

# --- Phase 2: 文本级候选过滤（避免全池 segment_effects） ---
LOCK_PAT = re.compile(r'这张卡不能作为.{0,6}素材')
# trigger_detector/rules_cardtype.py _rule_use_restriction 的触发正则（文本级近似）
UR_PATS = re.compile(
    r'不能作为.{0,10}(?:素材|召唤)'
    r'|不能当作.{0,10}(?:素材|召唤)'
    r'|不能用[^，。\n]{0,40}为素材[^，。\n]{0,100}(?:特殊召唤|融合|同调|超量|XYZ|链接|连接)'
    r'|作为.{0,15}(?:同调|融合|超量|链接|连接|XYZ)素材.{0,30}不能使用'
    r'|作为.{0,20}素材.{0,30}不是.{0,20}(?:不能使用|不能.{0,10}召唤)'
    r'|不能作为.{0,20}素材.{0,30}不是.{0,20}(?:不能使用|不能.{0,10}召唤)'
    r'|不是.{0,20}(?:昆虫族|龙族|魔法师族|战士族|机械族|不死族|水族|炎族|岩石族|鸟兽族|植物族|雷族|兽族|兽战士族|恐龙族|鱼族|海龙族|爬虫类族|念动力族|幻神兽族|创造神族|幻龙族|电子界族|幻想魔族).{0,10}(?:超量|同调|融合|链接|连接|XYZ).{0,10}不能使用'
)

cands = [(cid, desc) for cid, desc in rows if desc and (LOCK_PAT.search(desc) or UR_PATS.search(desc))]
print(f"文本候选卡数(lock或UR触发): {len(cands)}")

# --- Phase 3: 解析候选并分类 ---
n_ur_card = 0        # 有 USE_RESTRICTION 主效果
n_lock_card = 0      # 有 LOCK_USE_AS_MATERIAL_RESTRICTION self_lock（SELF/其他非OPPONENT）
n_ur_effect = 0      # USE_RESTRICTION 效果总数
n_lock_effect = 0    # LOCK_USE_AS_MATERIAL_RESTRICTION self_lock 效果总数
both_card = 0        # 同一张卡两路径都有
both_effect = 0      # 同一效果两路径都有（真正的双计点）
samples = []

for cid, desc in cands:
    card = DB.get_card(cid)
    if card is None:
        continue
    card.ceffects = segment_effects(card)
    ur_effs = [e for e in card.ceffects[ROW_MAIN]
               if get_trigger_condition(e) == TriggerCondition.USE_RESTRICTION]
    lock_effs = [e for e in card.ceffects[ROW_MAIN]
                 if any(l.lock_type == 'LOCK_USE_AS_MATERIAL_RESTRICTION' and l.scope != 'OPPONENT_ONLY'
                        for l in e.self_lock)]
    if ur_effs:
        n_ur_card += 1
        n_ur_effect += len(ur_effs)
    if lock_effs:
        n_lock_card += 1
        n_lock_effect += len(lock_effs)
    if ur_effs and lock_effs:
        both_card += 1
    # 同一 effect 双计?
    for e in ur_effs:
        if any(l.lock_type == 'LOCK_USE_AS_MATERIAL_RESTRICTION' and l.scope != 'OPPONENT_ONLY'
               for l in e.self_lock):
            both_effect += 1
            if len(samples) < 12:
                samples.append((card, e))

print(f"\n=== 分类统计 ===")
print(f"有 USE_RESTRICTION 主效果的卡:        {n_ur_card}")
print(f"有 LOCK_USE_AS_MATERIAL_RESTRICTION 的卡: {n_lock_card}")
print(f"两者都有的卡(卡级):                  {both_card}")
print(f"USE_RESTRICTION 效果总数:             {n_ur_effect}")
print(f"LOCK_USE_AS_MATERIAL_RESTRICTION 效果总数: {n_lock_effect}")
print(f"同一效果同时命中两路径(效果级双计):   {both_effect}")

# --- Phase 4: 样本双计金额 ---
print(f"\n=== 双计效果样本（≤12）===")
for card, e in samples:
    ur_pen = _use_restriction_penalty(card, None)
    ur_all = _use_restriction_penalty(card, None)
    lock_contrib = 0.0
    for l in e.self_lock:
        if l.lock_type == 'LOCK_USE_AS_MATERIAL_RESTRICTION' and l.scope != 'OPPONENT_ONLY':
            base = SELF_LOCK_PENALTIES.get(l.lock_type, -0.5)
            dmod = DURATION_MODIFIERS.get(l.duration, 1.0)
            tmod = TIMING_MODIFIERS.get(l.timing, 1.0)
            smod = 1.0 if l.scope == 'DECK_WIDE' else (0.65 if l.scope == 'BOTH_PLAYERS' else 0.5)
            lock_contrib += base * dmod * tmod * smod
    print(f"\n[{card.cname}] id={card.id}")
    print(f"  效果文本: {e.effect_text[:90] if e.effect_text else e.condition_text[:90]}")
    print(f"  self_lock: {[(l.lock_type, l.duration, l.timing, l.scope) for l in e.self_lock]}")
    print(f"  _use_restriction_penalty(card,None) = {ur_pen:.3f}   (整个卡的UR惩罚)")
    print(f"  LOCK_USE_AS_MATERIAL_RESTRICTION self_lock 贡献 = {lock_contrib:.3f}  (仅此效果的锁)")
    print(f"  _apply_self_lock_penalty(card) 全卡 = {_apply_self_lock_penalty(card):.3f}")

# --- Phase 5: 反向确认——LOCK 命中但 trigger 不是 USE_RESTRICTION 的效果（无双计，但同文本锁是否仍被 ACC 另计） ---
print(f"\n=== 反向抽样: LOCK_USE_AS_MATERIAL_RESTRICTION 且 trigger≠USE_RESTRICTION 的效果 ===")
n_reverse = 0
for cid, desc in cands:
    card = DB.get_card(cid)
    if card is None:
        continue
    card.ceffects = segment_effects(card)
    for e in card.ceffects[ROW_MAIN]:
        if (any(l.lock_type == 'LOCK_USE_AS_MATERIAL_RESTRICTION' and l.scope != 'OPPONENT_ONLY'
                for l in e.self_lock)
                and get_trigger_condition(e) != TriggerCondition.USE_RESTRICTION):
            n_reverse += 1
            if n_reverse <= 6:
                print(f"\n[{card.cname}] trigger={get_trigger_condition(e).name}")
                print(f"  文本: {e.effect_text[:90] if e.effect_text else e.condition_text[:90]}")
                print(f"  self_lock: {[(l.lock_type, l.scope) for l in e.self_lock]}")
print(f"反向(LOCK但非UR trigger)效果总数: {n_reverse}")
