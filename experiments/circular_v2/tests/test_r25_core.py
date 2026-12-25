"""R25 unit tests: virtual A-T, impedance counting, extractor, constraints."""
from experiments.circular_v2.r25 import cap_cache as CC
from experiments.circular_v2.r25 import constraints as C
from experiments.circular_v2.r25 import decks_r25 as DR
from experiments.circular_v2.r25 import discover_plan as DP
from experiments.circular_v2.r25 import impedance as IM
from experiments.circular_v2.r25 import model as M
from experiments.circular_v2.r25 import paths
from experiments.circular_v2.r25 import v2_db as DB
from experiments.circular_v2.r25 import virtual_cases as VC
from experiments.circular_v2.r25 import virtual_verify as VV
from experiments.circular_v2.r25 import zhanji_constraints as ZC


def _mode(ver, mode):
    return ver["opponent"] if mode == "opponent" else ver[mode]


def test_virtual_a_to_t_matches_independent_brute_force():
    sc = VC.scenarios()
    ver = VV.verify_all(sc)
    for sid, res in ver.items():
        for mode in ("independent", "co_usable", "temporal", "opponent",
                     "resolved"):
            got = C.solve(sc[sid], mode)["max_impedance"]
            assert got == res[mode], (sid, mode, got, res[mode])
    # specific expected profiles from the task statement
    assert [ver[k]["co_usable"] for k in "ABCD"] == [3, 3, 3, 3]
    assert ver["E"]["co_usable"] == 1
    assert ver["E"]["opponent"] == 1
    assert sc["E"]["actions"][1]["kind"] == "discard"
    assert sc["E"]["actions"][2]["kind"] == "lock"
    assert ver["K"]["co_usable"] == 0
    assert ver["L"]["co_usable"] == 0
    assert ver["M"]["co_usable"] == 0
    assert ver["N"]["co_usable"] == 0
    assert ver["O"]["co_usable"] == 3
    assert ver["O"]["opponent"] == 0
    assert ver["F"]["temporal"] == 2
    assert ver["G"]["temporal"] == 1
    assert ver["J"]["temporal"] == 1


def test_impedance_counting_one_effect_one_unit():
    caps = [
        M.Capability(kind="negate", card_id=1, effect_id="e1",
                     negate_mode="activate", negate_scope="omni",
                     hardness="hard", activation_group="1:e1"),
        M.Capability(kind="removal", card_id=2, effect_id="e2",
                     removal_subtype="destroy", target_scope="all",
                     target_count="all", activation_group="2:e2"),
        M.Capability(kind="removal", card_id=2, effect_id="e3",
                     removal_subtype="send_grave", target_scope="multi",
                     target_count=3, activation_group="2:e3"),
        M.Capability(kind="discard", card_id=3, effect_id="e4",
                     target_scope="random", target_count=2,
                     activation_group="3:e4"),
    ]
    v = IM.count_terminal(caps)
    assert v["impedance_units"] == 3
    assert v["negate_units"] == 1 and v["removal_units"] == 2
    assert v["field_wipe_units"] == 1
    assert v["discard_effect_units"] == 1
    assert v["discard_cards_known"] == 2
    assert IM.compare_vectors({"impedance": 3, "protections": 0},
                              {"impedance": 2, "protections": 1}) == "incomparable"


def test_extractor_key_cards():
    CC.clear()
    def one(cid, **kw):
        return any(all(c.to_dict().get(k) == v for k, v in kw.items())
                   for c in CC.caps_for(cid))
    assert one(64211118, kind="negate", negate_scope="monster",
               negate_mode="effect")
    assert one(92422871, kind="negate", negate_scope="spell_trap",
               negate_mode="activate", hardness="soft")
    assert one(39138610, kind="negate", negate_scope="omni",
               negate_mode="activate", hardness="hard")
    assert one(88021907, kind="removal", removal_subtype="send_grave",
               target_scope="multi", target_count=3)
    assert one(88021907, kind="discard", target_scope="random",
               target_count=1)
    assert one(17946349, kind="negate", effect_id="granted:e1@effop",
               negate_scope="omni", negate_mode="effect")
    assert one(13203964, kind="removal", target_scope="all")
    assert one(68934651, kind="negate", uses="counter_limited")
    assert one(84815190, kind="negate", negate_scope="omni",
               negate_mode="activate", hardness="hard")
    assert one(50954680, kind="negate", negate_scope="monster")
    assert one(79606837, kind="negate", negate_scope="omni", hardness="hard")
    assert one(24092792, kind="erase")
    assert one(13597785, kind="resource",
               subtypes=lambda v: False) is False
    assert one(13597785, kind="resource")
    assert one(13597785, kind="removal", removal_subtype="to_hand")
    assert one(59581480, kind="discard", target_scope="random",
               target_count=1)
    assert not one(59581480, kind="removal")
    assert one(85976588, kind="removal", removal_subtype="to_hand")
    assert one(56651978, kind="resource")
    assert one(5559570, kind="lock")


def test_zhanji_constraints_and_counterfactuals():
    base = ZC.base_scenario()
    m = C.all_metrics(base)
    assert m["independent_effect_units"] == 6
    assert m["co_usable"]["max_impedance"] == 6
    assert m["temporal"]["max_impedance"] == 6
    assert m["opponent_realized"]["max_impedance"] == 6
    assert m["resolved"]["max_impedance"] == 6
    v = ZC.variants()
    got = {k: C.solve(sc, "resolved")["max_impedance"]
           for k, sc in v.items()}
    assert got["base"] == 6
    assert got["superfact_negated"] == 4
    assert got["gy_target_banished"] == 4
    assert got["17946349_not_material"] == 5
    assert got["74652966_unavailable"] == 5
    assert got["extra_targets_removed"] == 5
    assert got["material_used_early"] == 2
    assert got["effect_already_used"] == 5
    assert got["zone_occupied"] == 4


def test_generic_discovery_smoke_without_acceptance_data():
    d = DR.read_ydk(paths.OUT / "decks" / "zhanji_r25_40_15.ydk")
    hand = [36521307, 27182739, 17946349, 87804365, 74652966]
    out = DP.discover(d, hand, target_units=6, budget=80)
    assert set(out["modes"]) == {"A", "B", "C"}
    for m in out["modes"].values():
        assert m["nodes"] >= 1
        assert "field_impedance" in m["best"]
        if m.get("constraints"):
            assert m["constraints"]["co_usable"] >= 1
    # answer isolation: generic modules must not embed acceptance card ids
    from experiments.circular_v2.r25 import acceptance_cases as AC
    ids = {str(x) for x in AC.ZHANJI["all_cards"] + AC.YAOSHENG["all_cards"]}
    for fn in ("discover_roles.py", "discover_base.py", "discover_state.py",
               "discover_eval.py", "discover_score.py", "discover_plan.py",
               "discover_constraints.py"):
        text = (paths.R25 / fn).read_text(encoding="utf-8")
        assert not any(i in text for i in ids), fn
    # deck copy legality
    assert len(d["main"]) == 40 and len(d["extra"]) == 15


def test_protection_lock_discard_and_direct_win_semantics():
    from experiments.circular_v2.r25 import semantic_audit as SA
    p = SA.protection_audit()
    assert p["11738489"]["blocks"]["destroy_effect"]
    assert p["11738489"]["blocks"]["target_banish"]
    assert not p["11738489"]["blocks"]["battle_destroy"]
    assert not p["11738489"]["blocks"]["tribute_cost"]
    assert p["16643334"]["blocks"]["target_banish"]
    assert not p["16643334"]["blocks"]["non_target_send"]
    assert p["13203964"]["protections"]
    lk = SA.lock_discard_audit()
    assert lk["59581480"]["discard"]
    assert not lk["59581480"]["removal"]
    assert "temporary_banish" in lk["59581480"]["discard"][0]["subtypes"]
    assert lk["13597785"]["removal"][0]["removal_subtype"] == "to_hand"
    assert lk["85976588"]["removal"][0]["target_zone"] == "ONFIELD"
    w = SA.win_audit()
    assert any(c["kind"] == "direct_win" for c in w["48995978"]["caps"])
    assert any(c["kind"] == "direct_win" for c in w["6165656"]["caps"])
    assert any(c["kind"] == "burn" for c in w["6165656"]["caps"])
