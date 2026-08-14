"""临时脚本：TRIGGER 原子 == 公共字段 等值校验（Phase A 双轨安全网）

对每张卡的每个 Effect 断言：
  1. TRIGGER_<NAME> 原子存在 iff eff.trigger_condition not in (None, UNKNOWN)
  2. get_trigger_condition(eff) == eff.trigger_condition（主枚举反解一致）
  3. get_trigger_decl(eff) 各字段 == eff 对应公共字段（复合/交替/约束/主语/子类型）

用法: python _tmp_trigger_equiv_check.py [N张卡] [--start N] [--full]
"""
import os, sys, io
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scorer"))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from model.card import get_trigger_condition, get_trigger_decl, get_trigger_atom, TriggerCondition

db = CardDatabase(os.path.join(ROOT, "cards.cdb"), os.path.join(ROOT, "strings.conf"))
ids = [r[0] for r in db.conn.execute("SELECT id FROM datas ORDER BY id")]
START = int(sys.argv[sys.argv.index("--start") + 1]) if "--start" in sys.argv else 0
N = len(ids) if "--full" in sys.argv else (int(sys.argv[1]) if len(sys.argv) > 1 else 3000)
ids = ids[START:N]
print(f"total cards: {len(ids)}, checking {len(ids)} cards (start={START})")

mismatches = []
n_effects = 0
n_with_atom = 0
for i, cid in enumerate(ids):
    card = db.get_card(cid)
    if card is None:
        continue
    try:
        card.ceffects = segment_effects(card)
    except Exception as e:
        mismatches.append((cid, card.cname, "PARSE_ERR", repr(e)))
        if len(mismatches) > 50:
            break
        continue
    for ri, row in enumerate(card.ceffects):
        for eff in row:
            n_effects += 1
            field_tc = eff._trigger_condition  # 解析期私有槽（Phase C 后公共字段已删）
            atom_tc = get_trigger_condition(eff)
            decl = get_trigger_decl(eff)
            # 断言1+2: 原子存在性 + 反解一致性
            has_field = field_tc is not None and field_tc != TriggerCondition.UNKNOWN
            has_atom = get_trigger_atom(eff) is not None
            if has_field != has_atom:
                mismatches.append((cid, card.cname, "ATOM_EXISTS", f"field={field_tc.name if field_tc else None} has_atom={has_atom}"))
                continue
            if has_atom and atom_tc != field_tc:
                mismatches.append((cid, card.cname, "ENUM_MISMATCH", f"field={field_tc.name} atom={atom_tc.name}"))
                continue
            if not has_field:
                continue
            n_with_atom += 1
            # 断言3: payload 家族字段一致
            for attr in ("compound_trigger", "alternative_trigger", "alt_largest_window_enum",
                         "trigger_constraint", "trigger_subject", "on_targeted_sub_type"):
                field_val = getattr(eff, "_" + attr)
                decl_val = getattr(decl, attr) if decl is not None else None
                if field_val != decl_val:
                    mismatches.append((cid, card.cname, f"DECL_{attr}", f"field={field_val!r} decl={decl_val!r}"))

print(f"\nchecked {N} cards, {n_effects} effects, {n_with_atom} with trigger atom")
if mismatches:
    print(f"FAIL: {len(mismatches)} mismatch(es)")
    for cid, cn, kind, detail in mismatches[:40]:
        print(f"  {cid} {cn} {kind}: {detail}")
    sys.exit(1)
print("PASS: TRIGGER atom == public field, 0 mismatch")
