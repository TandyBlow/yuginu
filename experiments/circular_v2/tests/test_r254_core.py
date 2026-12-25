from collections import Counter

from experiments.circular_v2.r252.world import World
from experiments.circular_v2.r252 import executor as EXE
from experiments.circular_v2.r253 import filters as FL
from experiments.circular_v2.r253 import locks as LK
from experiments.circular_v2.r254 import axes as AX, boundary as BD
from experiments.circular_v2.r254 import counterfactual as CF, paths as P
from experiments.circular_v2.r254 import profile as PR, relations as REL
from experiments.circular_v2.r254 import multiprob as MP


def test_ff_profile_and_known_cards():
    ff = PR.profile(38339996)
    assert "deck_summon" in ff["outputs"]["conditional"]
    assert ff["flags"]["hand_trap"] is True
    fighter = PR.profile(64612053)
    assert fighter["flags"]["self_special"] is True
    luo = PR.profile(29302858)
    assert any(n["kind"] == "reveal" and "ATTRIBUTE_FIRE" in
               PR.R.attr_names(n["filter"]) for n in luo["needs"])
    ghost = PR.profile(14558128)
    assert ghost["flags"]["hand_trap"] is True
    assert ghost["effects"]


def test_generic_lock_parser_and_target_match():
    locks = LK.extra_locks(16360142)
    assert locks and any(lk["allowed_races"] for lk in locks)
    ok, _ = LK.target_allows_locks(85692042, locks)
    assert ok
    k9 = LK.extra_locks(47960073)
    assert k9 and any(lk["allowed_setcards"] for lk in k9)
    ok_bad, _ = LK.target_allows_locks(88021907, k9)
    assert ok_bad is False
    syn = LK.extra_locks(64491754)
    assert syn and any(lk["allowed_types"] for lk in syn)


def test_xyz_same_name_distinct_entities_and_reuse():
    deck = {"main": [36521307] * 3 + [89631139] * 37,
            "extra": [88021907], "side": []}
    w = World(deck, hand=[], field=[36521307, 36521307, 36521307])
    ns, err = EXE.apply_xyz(
        w, {"op": "xyz_summon", "target": 88021907,
            "materials": [36521307, 36521307, 36521307]})
    assert err is None and ns is not None
    w1 = World(deck, hand=[], field=[36521307])
    ns1, err1 = EXE.apply_xyz(
        w1, {"op": "xyz_summon", "target": 88021907,
             "materials": [36521307, 36521307, 36521307]})
    assert ns1 is None and "material_absent" in err1


def test_extra_material_hyperedge_preserves_joint_requirement():
    deck = {"main": [36521307, 27182739] + [89631139] * 38,
            "extra": [85692042], "side": []}
    g = REL.build_graph(deck)
    h = [x for x in g["hyperedges"]
         if x["kind"] == "extra_material" and x["target"] == 85692042]
    assert h and h[0]["requirement"]["legal"]
    combos = h[0]["requirement"]["combinations"]
    assert any(set(cb) == {36521307, 27182739} for cb in combos)
    assert len(h[0]["inputs"]) == 2


def test_search_entry_axis_without_hardcoded_names():
    deck = {"main": [13597785, 56651978] + [89631139] * 38,
            "extra": [], "side": []}
    res = AX.discover_axes(deck)
    hit = [a for a in res["axes"]
           if a["meta"]["kind"] == "search_entry_chain"
           and a["meta"].get("searcher") == 13597785
           and 56651978 in a["meta"].get("targets", [])]
    assert hit


def test_counterfactual_joint_contribution_ff_chain():
    deck = {"main": [38339996] * 3 + [64612053] + [89631139] * 36,
            "extra": [], "side": []}
    j = CF.joint_contribution(deck, 38339996, 64612053)
    assert j["I"] > 0


def test_multiprob_vectors_and_pair_selectable_vs_joint():
    deck = {"main": [38339996] * 3 + [64612053] + [89631139] * 36,
            "extra": [], "side": []}
    tbl = MP.ff_copy_table(deck)
    assert len(tbl["vectors"]) == 16
    for row in tbl["vectors"]:
        assert 0.0 <= row["P_handtrap_legal"] <= 1.0
        assert 0.0 <= row["P_fire_resource_in_hand"] <= 1.0
    db = P.read_json(P.TACTICS_DB)
    d12 = P.read_ydk(P.R253_OUT / "budget_le_12.ydk")
    pp = MP.pair_probabilities(Counter(d12["main"]), Counter(d12["extra"]),
                               db["tactics"][0], db["tactics"][2])
    assert pp["P_A_and_B_joint"] <= pp["P_A_and_B_selectable"] <= \
        pp["P_A_or_B"] <= 1.0


def test_frozen_acceptance_cases_hash():
    import hashlib
    raw = (P.OUT / "acceptance_cases.json").read_bytes()
    frozen = P.read_json(P.OUT / "acceptance_freeze.json")
    assert hashlib.sha256(raw).hexdigest() == frozen["sha256"]
    assert len(P.read_json(P.OUT / "acceptance_cases.json")["cases"]) == 26
