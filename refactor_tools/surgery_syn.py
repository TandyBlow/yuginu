"""surgery_syn.py — scorer/scoring/syn.py 三个超 200 行函数手术(阶段1)。

classify_roles_full (303), _calc_role_score (651), _calc_trait_synergy (401)
均超 §5 的 200 行上限, 各抽私有 helper, 零行为变更。
技法 = 行号切片 + 倒序替换(底向上避免索引漂移) + dedent_n 剥缩进。

统一模式:
  role_score 每个 helper 接 base 返回 base (累加/再平衡均就地)。
  trait_synergy 是 trait_synergy 管道 (接 trait_synergy 返回 trait_synergy)。
  classify 3 helper 各自重算 atom-stats (25行冗余, 避免改 22 处 flag 引用)。

跨块共享局部变量提升为模块常量:
  core_roles → _CORE_ROLES (块A定义, 块F/M 用)。
  other_role_scores → _OTHER_ROLE_SCORES (块F定义, 块J/L/M/N 用)。
  bs_component: 块B(R9-R12) 定义+返回, 块L(FusionPayout) 收参 — 不提升, 按参传。

嵌套 helper 提升 (纯函数, 无闭包依赖):
  _extract_delta_level (trait_synergy 内 1683-1692) → 模块级。
  _covers_other_monsters (role_score 内 1304-1318) → 模块级。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'syn.py')

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()  # lines[i] = 行(i+1)


def block(s, e):
    return ''.join(lines[s - 1:e])


def dedent_n(text, n):
    out = []
    for ln in text.splitlines(keepends=True):
        if ln.strip() == '':
            out.append('\n')
            continue
        if ln.startswith(' ' * n):
            out.append(ln[n:])
        else:
            out.append(ln)
    return ''.join(out)


def rename(text):
    """把 core_roles/other_role_scores 局部名换为模块常量名。"""
    text = text.replace('core_roles', '_CORE_ROLES')
    text = text.replace('other_role_scores', '_OTHER_ROLE_SCORES')
    return text


# ==========================================================================
# 1. _calc_trait_synergy 手术 (1632-2032) — 底向上先做。
# ==========================================================================
# 提升 _extract_delta_level (def 1683, body 1684-1692): 含 def 行, 4 缩进 → 去 4 成模块级。
helper_ts_delta = dedent_n(block(1683, 1692), 4) + "\n\n\n"

# 块A: 1644-1681 + 1693-1800 (跳过嵌套 def _extract_delta_level 1682-1692)
TS_A_BODY = block(1644, 1681) + block(1693, 1800)
helper_ts_a = (
    "def _trait_overlap_core(card, deck, card_db):\n"
    + TS_A_BODY
    + "    return (trait_synergy, D_size, tuner_overlap, archetype_overlap_total, spirit_penalty)\n\n\n"
)

# 块B: archetype_synergy_bonus (1802-1841)
TS_B_BODY = block(1802, 1841)
helper_ts_b = (
    "def _trait_archetype_synergy_bonus(card, deck, D_size):\n"
    + TS_B_BODY
    + "    return archetype_synergy_bonus\n\n\n"
)

# 块C: trait_scarcity_bonus (1845-1896)
TS_C_BODY = block(1845, 1896)
helper_ts_c = (
    "def _trait_apply_scarcity_bonus(card, deck, card_db, trait_synergy, D_size):\n"
    + TS_C_BODY
    + "    return trait_synergy\n\n\n"
)

# 块D: ability_tag penalty (1898-1903)
TS_D_BODY = block(1898, 1903)
helper_ts_d = (
    "def _trait_apply_ability_tag_penalty(card, deck, trait_synergy, tuner_overlap, D_size):\n"
    + TS_D_BODY
    + "    return trait_synergy\n\n\n"
)

# 块E: field_cycle penalty (1905-1960)
TS_E_BODY = block(1905, 1960)
helper_ts_e = (
    "def _trait_apply_field_cycle_penalty(card, deck, trait_synergy, archetype_overlap_total, archetype_synergy_bonus, D_size):\n"
    + TS_E_BODY
    + "    return trait_synergy\n\n\n"
)

# 块F: lone_attacker discount (1962-1986)
TS_F_BODY = block(1962, 1986)
helper_ts_f = (
    "def _trait_apply_lone_attacker_discount(card, trait_synergy, archetype_overlap_total, D_size):\n"
    + TS_F_BODY
    + "    return trait_synergy\n\n\n"
)

# 块G: named_reference_synergy (1991-2030)
TS_G_BODY = block(1991, 2030)
helper_ts_g = (
    "def _trait_named_reference_synergy(card, deck, trait_synergy, D_size):\n"
    + TS_G_BODY
    + "    return trait_synergy\n\n\n"
)

TS_DOC = block(1633, 1643)
TS_NEW_BODY = (
    TS_DOC
    + "    (trait_synergy, D_size, tuner_overlap, archetype_overlap_total, spirit_penalty) = _trait_overlap_core(card, deck, card_db)\n"
    "    archetype_synergy_bonus = _trait_archetype_synergy_bonus(card, deck, D_size)\n"
    "    trait_synergy += archetype_synergy_bonus / max(D_size - 1, 1)\n"
    "    trait_synergy = _trait_apply_scarcity_bonus(card, deck, card_db, trait_synergy, D_size)\n"
    "    trait_synergy = _trait_apply_ability_tag_penalty(card, deck, trait_synergy, tuner_overlap, D_size)\n"
    "    trait_synergy = _trait_apply_field_cycle_penalty(card, deck, trait_synergy, archetype_overlap_total, archetype_synergy_bonus, D_size)\n"
    "    trait_synergy = _trait_apply_lone_attacker_discount(card, trait_synergy, archetype_overlap_total, D_size)\n"
    "    trait_synergy += spirit_penalty\n"
    "    trait_synergy = _trait_named_reference_synergy(card, deck, trait_synergy, D_size)\n"
    "    return max(trait_synergy, 0.0)\n"
)
TS_NEW = "def _calc_trait_synergy(card, deck, card_db=None):\n" + TS_NEW_BODY

lines[1631:2032] = (TS_NEW + "\n\n\n"
                    + helper_ts_delta + helper_ts_a + helper_ts_b + helper_ts_c
                    + helper_ts_d + helper_ts_e + helper_ts_f + helper_ts_g).splitlines(keepends=True)


# ==========================================================================
# 2. _calc_role_score 手术 (979-1629)
# ==========================================================================
# 提升 _covers_other_monsters (def 1304, body 1305-1318): 含 def 行, 4 缩进 → 去 4 成模块级。
helper_rs_cov = dedent_n(block(1304, 1318), 4) + "\n\n\n"

# 块A: R1-R8 (980-1009) — 跳过 982 行 core_roles 定义(已提升)。
RS_A_BODY = block(980, 981) + block(983, 1009)
helper_rs_a = (
    "def _score_core_roles(card, deck, roles, base):\n"
    + RS_A_BODY
    + "    return base\n\n\n"
)

# 块B: R9-R12 (1011-1088) — 返回 (base, bs_component)。bs_component 在 1051 初始化。
RS_B_BODY = block(1011, 1088)
helper_rs_b = (
    "def _score_r9_r12(card, deck, roles, base):\n"
    + RS_B_BODY
    + "    return base, bs_component\n\n\n"
)

# 块C: R13-R16 + Garnet (1090-1182)
RS_C_BODY = block(1090, 1182)
helper_rs_c = (
    "def _score_r13_r16(card, deck, roles, base):\n"
    + RS_C_BODY
    + "    return base\n\n\n"
)

# 块D: R20 GenericMaterialFodder (1184-1261)
RS_D_BODY = block(1184, 1261)
helper_rs_d = (
    "def _score_generic_material_fodder(card, deck, roles, base):\n"
    + RS_D_BODY
    + "    return base\n\n\n"
)

# 块E: R21 SacrificeOutlet (1263-1284)
RS_E_BODY = block(1263, 1284)
helper_rs_e = (
    "def _score_sacrifice_outlet(card, deck, roles, base):\n"
    + RS_E_BODY
    + "    return base\n\n\n"
)

# 块F: flat-sum other roles — 跳过 1287-1295 other_role_scores 定义(已提升)。
#   1286 注释 + 1296-1298 循环。
RS_F_BODY = block(1286, 1286) + block(1296, 1298)
RS_F_BODY = rename(RS_F_BODY)
helper_rs_f = (
    "def _apply_flat_other_roles(roles, base):\n"
    + RS_F_BODY
    + "    return base\n\n\n"
)

# 块G: soft endboard bonus (1300-1303 注释 + 1320-1330 循环, 跳过嵌套 def 1304-1318)
RS_G_BODY = block(1300, 1303) + block(1320, 1330)
helper_rs_g = (
    "def _calc_soft_endboard_bonus(card, roles, base):\n"
    + RS_G_BODY
    + "    return base\n\n\n"
)

# 块H: PASSIVE LOCK + DESTROY_SUBSTITUTE bonus (1332-1346)
RS_H_BODY = block(1332, 1346)
helper_rs_h = (
    "def _calc_passive_lock_bonus(card, base):\n"
    + RS_H_BODY
    + "    return base\n\n\n"
)

# 块I: event_summon bonus (1348-1374)
RS_I_BODY = block(1348, 1374)
helper_rs_i = (
    "def _calc_event_summon_bonus(card, deck, base):\n"
    + RS_I_BODY
    + "    return base\n\n\n"
)

# 块J: EndBoard coverage (1376-1442) — 用 other_role_scores(已提升)
RS_J_BODY = rename(block(1376, 1442))
helper_rs_j = (
    "def _calc_endboard_coverage(card, deck, roles, base):\n"
    + RS_J_BODY
    + "    return base\n\n\n"
)

# 块L: FusionPayout (1450-1502) — 用 other_role_scores(已提升); 收 bs_component
RS_L_BODY = rename(block(1450, 1502))
helper_rs_l = (
    "def _score_fusion_payout(card, deck, roles, base, bs_component):\n"
    + RS_L_BODY
    + "    return base\n\n\n"
)

# 块M: LinkClimber (1504-1576) — 用 core_roles + other_role_scores(已提升)
RS_M_BODY = rename(block(1504, 1576))
helper_rs_m = (
    "def _score_link_climber(card, deck, roles, base):\n"
    + RS_M_BODY
    + "    return base\n\n\n"
)

# 块N: TributeFodder (1578-1627) — 用 other_role_scores(已提升)
RS_N_BODY = rename(block(1578, 1627))
helper_rs_n = (
    "def _score_tribute_fodder(card, deck, roles, base):\n"
    + RS_N_BODY
    + "    return base\n\n\n"
)

RS_NEW_BODY = (
    "    roles = classify_roles_full(card, deck)\n"
    "    base = 0.0\n"
    "    base = _score_core_roles(card, deck, roles, base)\n"
    "    base, bs_component = _score_r9_r12(card, deck, roles, base)\n"
    "    base = _score_r13_r16(card, deck, roles, base)\n"
    "    base = _score_generic_material_fodder(card, deck, roles, base)\n"
    "    base = _score_sacrifice_outlet(card, deck, roles, base)\n"
    "    base = _apply_flat_other_roles(roles, base)\n"
    "    base = _calc_soft_endboard_bonus(card, roles, base)\n"
    "    base = _calc_passive_lock_bonus(card, base)\n"
    "    base = _calc_event_summon_bonus(card, deck, base)\n"
    "    base = _calc_endboard_coverage(card, deck, roles, base)\n"
    "    # --- R11 Beatstick: 若同时匹配 R9 (Buffer) 且 ATK ≥ 3000 → +0.5 ---\n"
    "    if \"Beatstick\" in roles and \"Buffer\" in roles and card.atk and card.atk >= 3000:\n"
    "        base += 0.5\n"
    "    base = _score_fusion_payout(card, deck, roles, base, bs_component)\n"
    "    base = _score_link_climber(card, deck, roles, base)\n"
    "    base = _score_tribute_fodder(card, deck, roles, base)\n"
    "    return base\n"
)
RS_NEW = "def _calc_role_score(card, deck):\n" + RS_NEW_BODY

lines[978:1629] = (RS_NEW + "\n\n\n"
                   + helper_rs_cov + helper_rs_a + helper_rs_b + helper_rs_c + helper_rs_d
                   + helper_rs_e + helper_rs_f + helper_rs_g + helper_rs_h + helper_rs_i
                   + helper_rs_j + helper_rs_l + helper_rs_m + helper_rs_n).splitlines(keepends=True)


# ==========================================================================
# 3. classify_roles_full 手术 (12-314)
# ==========================================================================
CR_S_BODY = block(16, 40)

CR_A_BODY = CR_S_BODY + "\n" + block(42, 121)
helper_cr_a = (
    "def _classify_core_roles(card, deck, roles):\n"
    "    # 收集原子统计\n"
    + CR_A_BODY
    + "\n\n\n"
)

CR_B_BODY = CR_S_BODY + "\n" + block(123, 219)
helper_cr_b = (
    "def _classify_aux_roles(card, deck, roles):\n"
    "    # 收集原子统计\n"
    + CR_B_BODY
    + "\n\n\n"
)

CR_C_BODY = CR_S_BODY + "\n" + block(221, 311)
helper_cr_c = (
    "def _classify_material_roles(card, deck, roles):\n"
    "    # 收集原子统计\n"
    + CR_C_BODY
    + "\n\n\n"
)

CR_NEW = (
    "def classify_roles_full(card: Card, deck: List[Card]) -> List[str]:\n"
    "    \"\"\"R1~R22 精确角色分类 —— 逐条对应 §5.5\"\"\"\n"
    "    roles: List[str] = []\n"
    "    _classify_core_roles(card, deck, roles)\n"
    "    _classify_aux_roles(card, deck, roles)\n"
    "    _classify_material_roles(card, deck, roles)\n"
    "    return list(set(roles))\n"
)

lines[11:314] = (CR_NEW + "\n\n\n"
                 + helper_cr_a + helper_cr_b + helper_cr_c).splitlines(keepends=True)


# ==========================================================================
# 4. 注入模块常量 _CORE_ROLES + _OTHER_ROLE_SCORES (import re 之后)
# ==========================================================================
CONST_BLOCK = (
    "\n_CORE_ROLES = [\"Starter\", \"Extender\", \"Searcher\", \"EndBoard\", \"Handtrap\", \"Recovery\", \"BoardBreaker\"]\n\n"
    "_OTHER_ROLE_SCORES = {\n"
    "    \"Floater\": 0.8, \"FusionPayout\": 2.0, \"LinkClimber\": 2.0, \"TributeFodder\": 1.2,\n"
    "    \"SelfSacrificingProtector\": 1.6, \"CounterTrap\": 1.5, \"SpellRemoval\": 1.0, \"NegateBait\": 0.5,\n"
    "    \"DrawEngine\": 1.0, \"Floodgate\": 1.5, \"RateLimiter\": 0.8, \"SpellTrapRemoval\": 1.0,\n"
    "}\n"
)
re_idx = None
for i, ln in enumerate(lines):
    if ln.strip() == 'import re':
        re_idx = i
        break
lines[re_idx + 1:re_idx + 1] = CONST_BLOCK.splitlines(keepends=True)


tail = ''.join(lines).rstrip() + '\n'

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(tail)

print(f"surgery done: {SRC}")
print(f"  trait_synergy: orchestrator + 7 helpers + _extract_delta_level promoted")
print(f"  role_score: orchestrator + 13 helpers + _covers_other_monsters promoted + _CORE_ROLES/_OTHER_ROLE_SCORES const")
print(f"  classify_roles: orchestrator + 3 role-group helpers (each recompute stats)")
print(f"  new total lines: {tail.count(chr(10))}")
