"""Board-state audit cases: Xyz, control, tokens."""
from experiments.circular_v2.r258 import engine as E, events_ext as EV
from experiments.circular_v2.r258 import state_ext as SE
from experiments.circular_v2.r258.audit_util import (
    XYZ_BASE, ctrl_total, drive, owner_total, spec, stop_main)


def case_xyz3():
    sp = spec([36521307], extra=[32289031], mzone=[
        {"code": 3723262, "position": 1, "sequence": 0},
        {"code": 13090893, "position": 1, "sequence": 1}])
    r, _, init = drive(sp, XYZ_BASE)
    final, raw = E.snapshot(r)
    r.close()
    mz = final["players"]["0"]["mzone"]
    assert len(mz) == 1 and mz[0]["code"] == 32289031 and \
        len(mz[0]["overlays"]) == 3
    assert SE.validate_state(final) == []
    assert ctrl_total(final) == ctrl_total(init)
    assert owner_total(final) == owner_total(init)
    return {"case": "xyz3_summon", "overlays": len(mz[0]["overlays"]),
            "physical": SE.physical_card_count(final, 0)}


def case_detach_equip():
    sp = spec([36521307], extra=[39987164], mzone=[
        {"code": 3723262, "position": 1, "sequence": 0},
        {"code": 13090893, "position": 1, "sequence": 1}],
        opp_mzone=[{"code": 36521307, "position": 1, "sequence": 0}])
    script = XYZ_BASE + [
        {"name": "SELECT_IDLECMD", "prefix": "activate:c39987164"}]
    r, _, _ = drive(sp, script)
    final, raw = E.snapshot(r)
    r.close()
    mz = final["players"]["0"]["mzone"]
    assert len(mz) == 1 and len(mz[0]["overlays"]) == 2
    eq = final["players"]["0"]["szone"]
    assert eq and eq[0]["code"] == 36521307 and eq[0]["equip"] and \
        eq[0]["owner"] == 1 and eq[0]["owner_known"]
    assert owner_total(final) == 25 and ctrl_total(final) == 25
    assert SE.physical_card_count(final, 0, "owner") == 14
    assert SE.physical_card_count(final, 1, "owner") == 11
    return {"case": "detach_equip", "overlays": len(mz[0]["overlays"]),
            "equip_owner": eq[0]["owner"]}


def case_xyz_leave():
    sp = spec([36521307, 53129443], extra=[2061963], mzone=[
        {"code": 3723262, "position": 1, "sequence": 0},
        {"code": 13090893, "position": 1, "sequence": 1}])
    script = XYZ_BASE + [
        {"name": "SELECT_IDLECMD", "prefix": "activate:c53129443"}]
    r, _, _ = drive(sp, script)
    final, raw = E.snapshot(r)
    EV.classify(r.session.events)
    r.close()
    grave = [e["code"] for e in final["players"]["0"]["grave"]]
    assert final["players"]["0"]["mzone"] == []
    for c in (2061963, 36521307, 3723262, 13090893):
        assert c in grave
    assert ctrl_total(final) == owner_total(final) == 25
    assert SE.validate_state(final) == []
    return {"case": "xyz_leave", "grave": grave}


def case_control():
    sp = spec([37520316], mzone=[{"code": 3723262, "position": 1,
                                  "sequence": 0}],
              opp_mzone=[{"code": 36521307, "position": 1, "sequence": 0}])
    script = [
        {"name": "SELECT_IDLECMD", "prefix": "activate:c37520316"},
        {"name": "SELECT_PLACE", "prefix": "place:"},
        {"name": "SELECT_CARD", "contains": "select:"},
        {"name": "SELECT_PLACE", "prefix": "place:"}]
    r, _, _ = drive(sp, script)
    final, raw = E.snapshot(r)
    r.close()
    mz = final["players"]["0"]["mzone"]
    stolen = [e for e in mz if e["code"] == 36521307]
    assert stolen and stolen[0]["owner"] == 1 and stolen[0]["owner_known"]
    assert SE.physical_card_count(final, 0) == 13
    assert SE.physical_card_count(final, 0, "owner") == 12
    assert SE.physical_card_count(final, 1, "owner") == 11
    assert owner_total(final) == ctrl_total(final) == 23
    return {"case": "control_transfer",
            "p0_ctrl": SE.physical_card_count(final, 0),
            "p0_owner": SE.physical_card_count(final, 0, "owner"),
            "p1_owner": SE.physical_card_count(final, 1, "owner")}


def case_tokens():
    sp = spec([73915051, 53129443])
    r, _, init = drive(sp, [{"name": "SELECT_IDLECMD",
                             "prefix": "activate:c73915051"}], max_steps=20)
    mid, raw = E.snapshot(r)
    assert len(mid["players"]["0"]["mzone"]) == 4
    assert SE.card_counts_by_zone(mid, 0)["tokens_on_field"] == 4
    phys_mid = SE.physical_card_count(mid, 0)
    assert phys_mid == 12 == SE.physical_card_count(init, 0)
    assert SE.rule_object_count(mid, 0) == phys_mid + 4
    assert SE.validate_state(mid) == []
    E.run_until(r, stop_main, max_steps=20, script=[{
        "name": "SELECT_IDLECMD", "prefix": "activate:c53129443"}])
    final, _ = E.snapshot(r)
    r.close()
    assert final["players"]["0"]["mzone"] == []
    assert SE.card_counts_by_zone(final, 0)["tokens_on_field"] == 0
    assert SE.physical_card_count(final, 0) == phys_mid
    return {"case": "tokens", "tokens": 4, "physical": phys_mid,
            "rule_objects": SE.rule_object_count(mid, 0)}
