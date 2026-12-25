"""Real-engine cases D7: other archetypes (Rescue-ACE, Salamangreat) + marginals."""
from experiments.circular_v2.r257 import cases_common as C
from experiments.circular_v2.r257 import paths as P

BE = 89631139


def _has(res, kind, code=None):
    for e in res.get("events") or ():
        if e.get("kind") == kind and (code is None or e.get("code") == code):
            return True
    return False


def _idle_after(res, chosen_prefix):
    seen = False
    for t in res.get("trace") or ():
        if not seen:
            seen = str(t.get("chosen")) .startswith(chosen_prefix)
            continue
        if t.get("prompt") == "SELECT_IDLECMD":
            return t.get("labels") or []
    return None


def _rescue_checks(res, rec):
    z0 = rec["final_state"]["zones"]["0"]
    codes = [e["code"] for e in z0["mzone"]]
    return {"starter_summoned": _has(res, "summoning", 65734501),
            "jet_spsummoned": _has(res, "spsummoned"),
            "add_trigger": _has(res, "chain_activate", 65734501),
            "jet_trigger": _has(res, "chain_activate", 64612053),
            "field_spell_added": 63899465 in z0["hand"],
            "two_bodies_field": codes.count(65734501) == 1 and
            codes.count(64612053) == 1,
            "no_xyz_rank4": not any(e.get("kind") == "spsummoned" and
                                    e.get("code") == 9608555
                                    for e in res.get("events") or ())}


def _sala_checks(res, rec):
    z0 = rec["final_state"]["zones"]["0"]
    codes = [e["code"] for e in z0["mzone"]]
    after = _idle_after(res, "select:c13173832") or []
    return {"starter_summoned": _has(res, "summoning", 11962031),
            "peacock_spsummoned": _has(res, "spsummoned", 89662401) or
            any(e.get("kind") == "spsummoned" for e in res.get("events") or ()),
            "gazelle_chain": _has(res, "chain_activate", 89662401),
            "wolverine_added_to_hand": 13173832 in z0["hand"],
            "two_bodies_field": codes.count(11962031) == 1 and
            codes.count(89662401) == 1,
            "no_xyz_at_resolution_idle": not any(
                str(x).startswith("spsummon") for x in after)}


def _write_marginals():
    audit = P.read_json(P.OUT / "audit_r256.json")
    cc = audit["part_b"]["copy_counts"]
    out = {"source": "r257_results/audit_r256.json:part_b.copy_counts",
           "note": "R25.6 vector components across copies 0..3 (same 8 target "
                   "tactics, replacement card 灰流丽); target first in lexicographic "
                   "AXES so any strict target gain wins",
           "cards": {}}
    for tag in ("equation", "joubu"):
        out["cards"][tag] = {"cid": cc[tag]["cid"], "name": cc[tag]["name"],
                             "rows": cc[tag]["rows"]}
    P.write_json(C.CASES / "d7_copy_marginals.json", out)
    return out


def run_all():
    out = {}
    _, out["rescue"] = C.run_spec(
        "d7_rescue_ace_combo", "D7 Rescue-ACE two-card combo",
        "summon 空中起吊员 -> add 总部; 空中灭火机 self-specials on trigger",
        C.make_deck([65734501, 64612053, 63899465], extra=[9608555]),
        [65734501, 64612053] + [BE] * 3,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "summon:c65734501"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_EFFECTYN", "player": 0, "prefix": "yes:c65734501"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c64612053"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c63899465"}],
        _rescue_checks, "prediction: 2 monsters on field from 2 hand cards, field "
        "spell added; no rank-4 Xyz (灭火机 level 6)",
        classification=["combo_state_delta", "resource_generation"],
        max_prompts=18, opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    _, out["sala"] = C.run_spec(
        "d7_salamangreat_combo", "D7 Salamangreat two-card combo",
        "summon 小妖 -> add 狼獾; 孔雀 self-specials when another Sala is summoned",
        C.make_deck([11962031, 89662401, 13173832], extra=[9608555]),
        [11962031, 89662401] + [BE] * 3,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "summon:c11962031"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_EFFECTYN", "player": 0, "prefix": "yes:c11962031"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c89662401"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c13173832"}],
        _sala_checks, "prediction: 2 bodies; 狼獾 to hand; level 2 + level 4 cannot "
        "Xyz 烈焰龙 (rank 4 needs two level 4)",
        classification=["combo_state_delta", "level_constraint"],
        max_prompts=16, opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    _write_marginals()
    return {k: v["engine_verification"] for k, v in out.items()}
