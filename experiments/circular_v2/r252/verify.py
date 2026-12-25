"""G1/G2/G3 verification summary over real-engine plan replay."""
from . import engine_exec as EE
from . import schema as S

GHOST_OGRE = 59438930
DEFAULT_OPP = [GHOST_OGRE, 89631139, 89631139, 89631139, 89631139]


def _target_ent(snap, target):
    if not snap:
        return None
    for e in snap.get("our_field") or ():
        if int(e["code"]) == int(target):
            return e
    return None


def _material_ok(ent, material_card=None, material_filter=None):
    if ent is None:
        return False, "target_absent"
    mats = [int(x) for x in ent.get("overlays") or ()]
    if material_card is not None and int(material_card) not in mats:
        return False, "required_material_absent"
    if material_filter and not any(S.matches_filter(m, material_filter)
                                   for m in mats):
        return False, "material_filter_failed"
    return True, "ok"


def verify_plan(deck, plan, hand=None, field=(), grave=(), szone=(),
                material_card=None, material_filter=None, opp_hand=None,
                probe=True, probe_detach_cid=None, seed=7,
                opp_probe_code=GHOST_OGRE, max_prompts=240):
    """Run plan and return G1/G2/G3 checks plus compact engine evidence."""
    opp_hand = list(opp_hand if opp_hand is not None else DEFAULT_OPP)
    out = EE.replay_plan(
        deck, plan, hand=hand, field=field, grave=grave, szone=szone,
        opp_hand=opp_hand, seed=seed, probe_code=None,
        end_turn=False, same_turn=bool(probe), opp_probe_code=opp_probe_code,
        probe_detach_cid=probe_detach_cid, max_prompts=max_prompts)
    steps = plan.get("steps") or ()
    target = plan.get("target") or next(
        (s["target"] for s in steps if s.get("op") == "xyz_summon"), None)
    pre = out.get("pre_probe") or {}
    ent_pre = _target_ent(pre, target) if target else None
    ent_final = _target_ent(out.get("final"), target) if target else None
    g1 = bool(out.get("ok") and ent_pre is not None)
    g2_ok, g2_reason = _material_ok(ent_pre, material_card, material_filter)
    pr = out.get("probe") or {}
    g3 = bool(pr.get("offered") and pr.get("used") and pr.get("negated"))
    grant_link = None
    if material_card is not None:
        for e in out.get("probe_events") or ():
            if e.get("kind") == "chain_activate" and \
                    e.get("controller") == 0 and \
                    e.get("desc_code") == int(material_card):
                grant_link = e
                break
    survived = ent_final is not None
    return {
        "ok": bool(out.get("ok")),
        "mismatch": out.get("mismatch"),
        "warnings": out.get("warnings"),
        "target": target,
        "target_plan": plan.get("target"),
        "g1_legal_xyz": g1,
        "g2_material_condition": bool(g2_ok), "g2_reason": g2_reason,
        "g3_granted_negate": g3,
        "g3_grant_chain_link": grant_link,
        "target_survived_probe": survived,
        "probe": pr,
        "probe_events": out.get("probe_events") or [],
        "pre_probe": pre,
        "final": out.get("final"),
        "trace": out.get("trace") or [],
        "core_errors": out.get("core_errors") or [],
        "hand_sent": list(hand) if hand is not None else None,
    }
