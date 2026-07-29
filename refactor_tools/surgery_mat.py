"""surgery_mat.py — scorer/scoring/mat.py 函数手术(阶段1)。

三个 >200 行的顶层函数的【中间块】抽为顶层私有 phase 函数, 序言(prologue 初始化)
和 return 尾巴原样保留, 中间用 4 空格缩进的 phase 调用替换。

  _calc_db  (121-378)  → _db_phase1/2/3   (prologue 123-133, mid 135-376, return 378)
  _calc_obb (383-640)  → _obb_break_loop/_obb_tail  (prologue 388-458, mid 460-639, return 640)
  _calc_vul (645-1417) → _vul_prologue + _vul_phaseA/B/C/D
                         (prologue 649-648=仅def, mid 649-1416, return 1417)

状态线程:
  phase 签名统一 def _X_phase(card, opp, profile, ctx, score) -> float。
  - _calc_db:  prologue 自建 ctx = {"total_threats":..,"max_ss":..} 后调用
  - _calc_vul: prologue(ctx,score) 内部建 ctx[派生标志], 后续 phase 读 ctx
  - _calc_obb: prologue 计算出 core_scores/c_removal_atoms/... 后用字面量建 ctx 调用

块代码原样作函数体(基础4空格缩进 = 新函数体4空格), 末尾加 `    return score`。
逆序 slice 替换避免行号偏移。等价性由 refactor_equiv.py check 兜底。

a.value bug (mat.py:771-772) 在 _vul_prologue 块内, 原样保留不动。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'mat.py')

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()


def block(s, e):
    return ''.join(lines[s - 1:e])


def make_phase(name, s, e, ctx_keys=(), acc='score', ret='score'):
    """取原行 s..e 作函数体(4空格缩进保留), 末尾加 `return <ret>`。
    acc: 累积参数名(默认 score)。ret: 返回变量名(默认 score)。
    ctx_keys: 该 phase 需从 ctx 取出的 prologue 变量名(裸引用), 函数体开头插入提取行。"""
    body = block(s, e).rstrip('\n')
    prelude = ''.join(f'    {k} = ctx["{k}"]\n' for k in ctx_keys)
    return (f"def {name}(card, opp, profile, ctx, {acc}):\n" + prelude + body
            + f"\n    return {ret}\n\n\n")


def make_prologue_with_ctx_write(name, s, e, ctx_keys, acc='score', ret='score'):
    """prologue: 计算 ctx_keys 为局部后, 末尾(return 前)写回 ctx[key]=key。"""
    body = block(s, e).rstrip('\n')
    writeback = ''.join(f'    ctx["{k}"] = {k}\n' for k in ctx_keys)
    return (f"def {name}(card, opp, profile, ctx, {acc}):\n" + body + "\n" + writeback
            + f"    return {ret}\n\n\n")


# ============ _calc_db ============
# prologue 123-133(profile/score/total_threats/max_ss/#1 SS) 保留; 134 空行保留
# 块: 135-246 / 248-306 / 308-376;  return clamp(score,0,10) @378 保留
db_p1 = make_phase('_db_phase1', 135, 246, ctx_keys=('total_threats',))
db_p2 = make_phase('_db_phase2', 248, 306, ctx_keys=('max_ss',))
db_p3 = make_phase('_db_phase3', 308, 376)
DB_MID_S, DB_MID_E = 135, 376   # 整段中间(含两块间空行 247/307)用 orchestrator 替换
db_orchestrator = (
    '    ctx = {"total_threats": total_threats, "max_ss": max_ss}\n'
    '    score = _db_phase1(card, opp, profile, ctx, score)\n'
    '    score = _db_phase2(card, opp, profile, ctx, score)\n'
    '    score = _db_phase3(card, opp, profile, ctx, score)\n'
)

# ============ _calc_obb ============
# prologue 383-458(def+docstring+core_scores+收集原子+self_select+obb_score=0.0) 保留
# 块: 460-587 (break loop) / 589-639 (tail);  return clamp @640 保留
# obb_tail 596 行 `profile = _profile_opponent(opp)` 会重赋值 profile(参数) — 局部合法。
# obb 用 obb_score 作 break-loop 累积器(返回 obb_score); tail 收 obb_score 作输入,
# 内部算出 score 并 return score(尾部 `score = 5.0; score += obb_score*0.5 ...`)。
obb_loop = make_phase('_obb_break_loop', 460, 587, acc='obb_score', ret='obb_score',
                      ctx_keys=('core_scores', 'c_removal_atoms', 'c_negate_atoms', 'c_has_non_target'))
obb_tail = make_phase('_obb_tail', 589, 639, acc='obb_score', ret='score',
                      ctx_keys=('core_scores',))
# 但 prologue 里 profile 还没算! 原代码 obb 在 596(tail) 才 _profile_opponent。
# break_loop(460-587) 不读 profile。所以 prologue 不需 profile。ctx 建在 prologue 末(obb_score=0.0 后)。
# orchestrator 需要在 obb_score=0.0 之后建 ctx。我们替换 460-639 整段:
OBB_MID_S, OBB_MID_E = 460, 639
# obb prologue 不算 profile(原代码 596 行才 _profile_opponent, 在 _obb_tail 内)。
# _obb_break_loop 不读 profile; _obb_tail 自己重算 profile(参数局部重赋值合法, 用前先算)。
# 故 orchestrator 传 None 给 profile 占位, 不影响行为。
obb_orchestrator = (
    '    ctx = {"core_scores": core_scores, "c_removal_atoms": c_removal_atoms,\n'
    '           "c_negate_atoms": c_negate_atoms, "c_has_non_target": c_has_non_target,\n'
    '           "_mat_opponent_self_select": _mat_opponent_self_select}\n'
    '    obb_score = _obb_break_loop(card, opp, None, ctx, obb_score)\n'
    '    score = _obb_tail(card, opp, None, ctx, obb_score)\n'
)

# ============ _calc_vul ============
# prologue 仅 def+docstring 645-648; 块 649-1416 全是 phase; return clamp(score,1,10) @1417
# _vul_prologue(649-815) 计算 5 个派生标志为局部, 末尾写回 ctx; 后续 phase 读 ctx
# phaseC 原 1018-1264(247行) 超200, 按"条件保护尾/触发等待"边界再拆为 C1(1018-1160)+C2(1162-1264)
VUL_CTX_KEYS = ('is_designed_floater', 'is_ignition_only', 'has_self_destruct_on_summon',
                'self_destruct_is_mandatory', 'effective_atk')
vul_pro = make_prologue_with_ctx_write('_vul_prologue', 649, 815, VUL_CTX_KEYS)
vul_a = make_phase('_vul_phaseA', 818, 891, ctx_keys=VUL_CTX_KEYS)
vul_b = make_phase('_vul_phaseB', 893, 1016, ctx_keys=('is_ignition_only',))
vul_c1 = make_phase('_vul_phaseC1', 1018, 1160, ctx_keys=('is_ignition_only',))
vul_c2 = make_phase('_vul_phaseC2', 1162, 1264)
vul_d = make_phase('_vul_phaseD', 1266, 1416,
                   ctx_keys=('is_designed_floater', 'is_ignition_only',
                             'has_self_destruct_on_summon', 'self_destruct_is_mandatory'))
VUL_MID_S, VUL_MID_E = 649, 1416
# _calc_vul prologue 是 def+docstring(645-648), main 在 649 前已 `profile=..score=5.0`?
# 不! 原 _calc_vul 649-650 是 profile/score 初始化。我们把 649-815 全归 _vul_prologue,
# 所以 orchestrator 必须自己 init profile+score, 再调 prologue。
vul_orchestrator = (
    '    profile = _profile_opponent(opp)\n'
    '    score = 5.0\n'
    '    ctx = {}\n'
    '    score = _vul_prologue(card, opp, profile, ctx, score)\n'
    '    score = _vul_phaseA(card, opp, profile, ctx, score)\n'
    '    score = _vul_phaseB(card, opp, profile, ctx, score)\n'
    '    score = _vul_phaseC1(card, opp, profile, ctx, score)\n'
    '    score = _vul_phaseC2(card, opp, profile, ctx, score)\n'
    '    score = _vul_phaseD(card, opp, profile, ctx, score)\n'
)

# ============ 逆序 slice 替换(行号大的先, 避免偏移) ============
# _calc_vul
lines[VUL_MID_S - 1:VUL_MID_E] = [vul_orchestrator]
# _calc_obb
lines[OBB_MID_S - 1:OBB_MID_E] = [obb_orchestrator]
# _calc_db
lines[DB_MID_S - 1:DB_MID_E] = [db_orchestrator]

# ============ 追加 phase 函数到文件末尾 ============
new_text = ''.join(lines).rstrip() + '\n\n\n' + db_p1 + db_p2 + db_p3 + obb_loop + obb_tail + vul_pro + vul_a + vul_b + vul_c1 + vul_c2 + vul_d

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

print(f"surgery done: {SRC}")
print(f"  new total lines: {new_text.count(chr(10))}")
print(f"  _calc_db -> _db_phase1/2/3")
print(f"  _calc_obb -> _obb_break_loop / _obb_tail")
print(f"  _calc_vul -> _vul_prologue + _vul_phaseA/B/C1/C2/D")
