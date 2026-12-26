"""Misc board-state audit cases: pendulum, equip, trap, banish."""
from experiments.circular_v2.r258 import engine as E, state_ext as SE
from experiments.circular_v2.r258.audit_util import drive, spec


def case_pendulum():
    sp = spec([53129443], mzone=[{"code": 66150724, "position": 1,
                                  "sequence": 0}])
    r, _, _ = drive(sp, [{"name": "SELECT_IDLECMD",
                          "prefix": "activate:c53129443"}], max_steps=30)
    final, raw = E.snapshot(r)
    r.close()
    ef = final["players"]["0"]["extra_faceup"]
    assert len(ef) == 1 and ef[0]["code"] == 66150724 and ef[0]["pendulum"]
    assert final["players"]["0"]["extra"] == []
    assert SE.physical_card_count(final, 0) == 12
    return {"case": "pendulum_extra", "extra_faceup": [e["code"] for e in ef]}


def case_equip():
    sp = spec([56747793], mzone=[{"code": 3723262, "position": 1,
                                  "sequence": 0}])
    script = [
        {"name": "SELECT_IDLECMD", "prefix": "activate:c56747793"},
        {"name": "SELECT_PLACE", "prefix": "place:"},
        {"name": "SELECT_CARD", "contains": "select:"}]
    r, _, _ = drive(sp, script)
    final, _ = E.snapshot(r)
    r.close()
    sz = final["players"]["0"]["szone"]
    assert len(sz) == 1 and sz[0]["code"] == 56747793 and sz[0]["equip"]
    assert SE.physical_card_count(final, 0) == 12
    return {"case": "equip_spell", "equip": True}


def case_trap_monster():
    sp = spec([], szone=[{"code": 26905245, "position": 10, "sequence": 0}])
    r, _, _ = drive(sp, [{"name": "SELECT_CHAIN",
                          "prefix": "chain:0:c26905245"}], max_steps=20)
    final, _ = E.snapshot(r)
    r.close()
    mz = final["players"]["0"]["mzone"]
    assert len(mz) == 1 and mz[0]["code"] == 26905245 and mz[0]["trap_monster"]
    assert final["players"]["0"]["szone"] == []
    assert SE.physical_card_count(final, 0) == 11
    return {"case": "trap_monster", "trap_monster": True}


def case_temp_banish():
    sp = spec([], mzone=[{"code": 3723262, "position": 1, "sequence": 0}],
              szone=[{"code": 36261276, "position": 10, "sequence": 0}])
    script = [{"name": "SELECT_CHAIN", "prefix": "chain:0:c36261276"},
              {"name": "SELECT_CARD", "contains": "select:"}]
    r, _, _ = drive(sp, script, max_steps=20)
    mid, _ = E.snapshot(r)
    assert [e["code"] for e in mid["players"]["0"]["banished"]] == [3723262]
    assert mid["players"]["0"]["mzone"] == []
    assert SE.physical_card_count(mid, 0) == 12
    returned = None
    for _ in range(120):
        st, _ = E.snapshot(r)
        if st["players"]["0"]["mzone"] and not st["players"]["0"]["banished"]:
            returned = st
            break
        if not r.at_prompt():
            break
        c = E.auto_pick(r)
        if c is None:
            break
        E.respond(r, c)
    r.close()
    assert returned is not None and returned["phase"] == 512
    return {"case": "temp_banish", "return_phase": returned["phase"]}
