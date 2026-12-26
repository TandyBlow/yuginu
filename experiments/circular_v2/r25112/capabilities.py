"""Factual terminal-capability predicates over one virtual route state.

No card is given a preference: every predicate is a rules-level fact read
from zones, flags, step log and card metadata. No weights are assigned.
"""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112.constants import EXTRA_BASE

LINK_IDS = (2463794, 49867899)
CAESAR = 79559912
DESIRAE = 82135803
REX = 11464648
SEQ = 49867899
REQ = 2463794
LACRIMA_F = 46640168


from experiments.circular_v2.r25112.capabilities_helpers import (
    _feat,
    _is_light_fiend,
    _is_link,
    _link_rating,
    _equips,
    _link_sum_on,
    _steps,
    _step_cards,
    _step_values,
    _used_effect,
    _used_normal,
    _extra_component_cost,
    _hand_comp_left,
    _grave_light_fiends,
    _grave_usable,
    _has_zone_action)


def evaluate(pool, st, opts=None):
    """Return sorted capability keys for one terminal state."""
    caps = set()
    field = st["field"]
    grave = st["grave"]
    steps = _steps(st)
    if steps:
        caps.add("expand")
    normal_used = _used_normal(st)
    if not normal_used:
        caps.add("normal_unused")
    if _extra_component_cost(st):
        caps.add("extra_component_cost")
    else:
        caps.add("no_extra_component_cost")
    if 2463794 in field or 2463794 in st.get("szone", {}) or \
            2463794 in _step_values(st, "target") or \
            2463794 in _step_values(st, "card"):
        caps.add("enter_requiem")
    targets = _step_values(st, "target")
    if any(t in EXTRA_BASE for t in targets) or st.get("extra_req"):
        caps.add("extra_summon_used")
    fmons = [(int(c), int(n)) for c, n in field.items() if int(n) > 0]
    if fmons:
        caps.add("field_ge_1")
    if sum(n for c, n in fmons if
           pool.feat(c).get("level") == 6 and
           pool.feat(c).get("race") == 8) >= 2:
        caps.add("two_lvl6_fiends")
    if int(field.get(CAESAR, 0)) > 0:
        caps.add("caesar_field")
        mats = ((st.get("flags") or {}).get("xyz_mats") or {}).get(
            str(CAESAR)) or []
        if len(mats) >= 1:
            caps.add("caesar_1mat")
        if len(mats) >= 2:
            caps.add("caesar_2mat")
            caps.add("caesar_two_negates")
    dsum = _link_sum_on(pool, st, DESIRAE)
    if int(field.get(DESIRAE, 0)) > 0:
        caps.add("desirae_field")
        eqs = [e for e in _equips(st) if int(e["target"]) == DESIRAE]
        if any(int(e["equip"]) == SEQ for e in eqs):
            caps.add("desirae_equip_seq")
        if eqs:
            caps.add("desirae_equipped_any")
        if dsum >= 1:
            caps.add("desirae_negate_any")
        if dsum >= 2:
            caps.add("desirae_negate_two")
    rsum = _link_sum_on(pool, st, REX)
    if int(field.get(REX, 0)) > 0:
        caps.add("rextremende_field")
        eq = [e for e in _equips(st) if int(e["target"]) == REX and
              int(e["equip"]) in LINK_IDS]
        if eq:
            caps.add("rextremende_equipped")
            caps.add("rextremende_immune")
    eq_all = _equips(st)
    if any(int(e["equip"]) == SEQ for e in eq_all):
        caps.add("protect_target")
    if any(("不能作为效果的对象" in (pool.feat(int(c)).get("desc") or "") or
            "不会成为效果的对象" in (pool.feat(int(c)).get("desc") or ""))
           for c, n in fmons):
        caps.add("protect_target")
    if "rextremende_immune" in caps:
        caps.add("protect_effect")
    if _used_effect(st, 46640168, "e1"):
        caps.add("lacrima_revive_or_hand_used")
    if _used_effect(st, 46640168, "e3"):
        caps.add("lacrima_grave_burn_used")
    if _used_effect(st, 98567237, "e2"):
        caps.add("tract_grave_fusion_used")
    if _used_effect(st, SEQ, "e1"):
        caps.add("seq_grave_fusion_used")
    if _used_effect(st, REX, "e1"):
        caps.add("rextremende_summon_mill_used")
    if _used_effect(st, 28803166, "e1"):
        caps.add("lacrima_dump_used")
    if _used_effect(st, 60764609, "e3"):
        caps.add("engraver_grave_revive_used")
    if _used_effect(st, 97651498, "e1"):
        caps.add("lurrie_self_summon_used")
    disruption = ("caesar_1mat" in caps or "desirae_negate_any" in caps)
    protection = ("protect_target" in caps or "protect_effect" in caps)
    if disruption:
        caps.add("disruption_any")
    if protection:
        caps.add("protection_any")
    # independent disruption uses inside one state
    uses = 0
    if "caesar_2mat" in caps:
        uses += 2
    elif "caesar_1mat" in caps:
        uses += 1
    if "desirae_negate_any" in caps:
        uses += 1
    if uses >= 2:
        caps.add("disruption_two_independent")
    if "desirae_negate_two" in caps:
        caps.add("negate_two_at_once")
    eff = any(k in caps for k in ("caesar_2mat", "desirae_negate_two",
                                  "rextremende_immune"))
    if eff:
        caps.add("effective_terminal_any")
        if not normal_used:
            caps.add("effective_terminal_normal_preserved")
        if "no_extra_component_cost" in caps:
            caps.add("effective_terminal_no_extra_hand_cost")
    if _grave_usable(pool, st):
        caps.add("grave_usable_resource")
        caps.add("next_turn_resource")
    if _has_zone_action(pool, st, opts):
        caps.add("has_zone_action")
    if any(int(grave.get(c, 0)) > 0 for c in (DESIRAE, REX, LACRIMA_F)):
        caps.add("extra_monster_in_grave")
    if int(field.get(46640168, 0)) > 0:
        caps.add("lacrima_fusion_field")
    return sorted(caps)


PRIMARY_EFFECTIVE = ("caesar_2mat", "caesar_two_negates",
                     "desirae_equip_seq", "desirae_negate_two",
                     "rextremende_immune")
TERMINAL_TYPES = {"caesar": ("caesar_1mat", "caesar_2mat"),
                  "desirae": ("desirae_negate_any", "desirae_negate_two"),
                  "rextremende": ("rextremende_immune",)}
