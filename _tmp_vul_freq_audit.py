"""Scan: does FREQUENCY_RESTRICTION atom flip has_gy_core_effect in vul_phaseB? (adversarial audit)"""
import os, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scorer"))

from database.card_db import CardDatabase, TYPE_MONSTER
from parser.text_parser import segment_effects
from model.card import ROW_MAIN, TriggerCondition

GY_CORE = {TriggerCondition.ON_DESTROYED, TriggerCondition.ON_EFFECT_DESTROYED,
           TriggerCondition.ON_SENT_TO_GY, TriggerCondition.ON_BANISHED}


def best_detail(ceffects, exclude_freq):
    if not any(ceffects):
        return None
    best_val = -1.0
    best_tc = None
    best_atom = None
    for e in ceffects[ROW_MAIN]:
        for a in e.atoms:
            if exclude_freq and a.type == "FREQUENCY_RESTRICTION":
                continue
            if a.base_value > best_val:
                best_val = a.base_value
                best_tc = e.trigger_condition
                best_atom = a.type
    return (best_val, best_tc, best_atom)


def core_flag(ceffects, exclude_freq):
    """Replicate vul_phaseB max() logic. exclude_freq=True simulates pre-migration (no freq atoms)."""
    if not any(ceffects):
        return False
    best_val = -1.0
    best_tc = None
    for e in ceffects[ROW_MAIN]:
        for a in e.atoms:
            if exclude_freq and a.type == "FREQUENCY_RESTRICTION":
                continue
            if a.base_value > best_val:
                best_val = a.base_value
                best_tc = e.trigger_condition
    return best_tc is not None and best_tc in GY_CORE


db = CardDatabase(os.path.join(ROOT, "cards.cdb"), os.path.join(ROOT, "strings.conf"))
conn = db.conn
ids = [r[0] for r in conn.execute("SELECT id FROM datas ORDER BY id")]
print(f"total cards: {len(ids)}")

flips = []
freq_atom_cards = 0
t0 = time.time()
for i, cid in enumerate(ids):
    card = db.get_card(cid)
    if card is None:
        continue
    if not (card.ctype & TYPE_MONSTER):
        continue
    try:
        card.ceffects = segment_effects(card)
    except Exception:
        continue
    with_freq = core_flag(card.ceffects, exclude_freq=False)
    without_freq = core_flag(card.ceffects, exclude_freq=True)
    # count cards that have any FREQUENCY_RESTRICTION atom in ROW_MAIN
    has_fr = any(a.type == "FREQUENCY_RESTRICTION" for e in card.ceffects[ROW_MAIN] for a in e.atoms)
    if has_fr:
        freq_atom_cards += 1
    if with_freq != without_freq:
        # record detail
        best_w = best_detail(card.ceffects, False)
        best_o = best_detail(card.ceffects, True)
        flips.append((cid, card.cname, with_freq, without_freq, best_w, best_o))
        if len(flips) >= 30:
            break
dt = time.time() - t0
print(f"scanned {i+1} cards in {dt:.1f}s")
print(f"monster cards with FREQUENCY_RESTRICTION atom in ROW_MAIN: {freq_atom_cards}")
print(f"FLIPS (with_freq != without_freq): {len(flips)}")
for cid, cn, wf, of, bw, bo in flips:
    print(f"  {cid} {cn}: with={wf} without={of}")
    print(f"    best_with    -> {bw}")
    print(f"    best_without -> {bo}")
