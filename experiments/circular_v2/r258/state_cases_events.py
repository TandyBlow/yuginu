"""Event-negation audit cases over real engine traces."""
from experiments.circular_v2.r258 import engine as E, events_ext as EV
from experiments.circular_v2.r258 import state_ext as SE
from experiments.circular_v2.r258.audit_util import drive, spec


def case_summon_negated():
    sp = spec([38339996], opp_szone=[{"code": 41420027, "position": 10,
                                      "sequence": 0}])
    r = E.open_arena(sp)
    tr = []
    for _ in range(20):
        if not r.at_prompt():
            break
        p = r.prompt()
        nm = p.get("name")
        if nm == "SELECT_IDLECMD" and p.get("player") == 0:
            c = E.find(r, prefix="summon:c38339996")
        elif nm == "SELECT_CHAIN" and p.get("player") == 1:
            c = E.find(r, prefix="chain:0:c41420027")
        else:
            c = None
        if c is None:
            c = E.auto_pick(r)
        if c is None:
            break
        tr.append(c.get("label"))
        E.respond(r, c)
        if len(tr) > 8 and nm == "SELECT_IDLECMD" and p.get("player") == 0:
            break
    ev = EV.classify(r.session.events)
    st, _ = E.snapshot(r)
    r.close()
    ng = ev["negations"]
    assert ng["summon_negated"] and 41420027 in ng["negator_codes"]
    assert 38339996 in ng["negated_codes"]
    assert st["players"]["0"]["mzone"] == []
    assert st["players"]["1"]["lp"] == 4000
    return {"case": "summon_negated", "negations": {
        k: ng[k] for k in ("summon_negated", "negator_codes",
                           "negated_codes")}}


def case_activation_negated():
    deck = [38339996] * 3 + [73915051] * 7
    sp = spec([32807846], deck=deck,
              opp_szone=[{"code": 41420027, "position": 10, "sequence": 0}])
    script = [{"name": "SELECT_IDLECMD", "prefix": "activate:c32807846"},
              {"name": "SELECT_CHAIN", "player": 1,
               "prefix": "chain:0:c41420027"}]
    r, _, _ = drive(sp, script, max_steps=15)
    ev = EV.classify(r.session.events)
    r.close()
    ng = ev["negations"]
    assert ng["activation_negated"] and not ng["effect_negated"]
    assert ng["negator_codes"] == [41420027]
    assert ng["negated_codes"] == [32807846]
    return {"case": "activation_negated", "negations": {
        k: ng[k] for k in ("activation_negated", "effect_negated",
                           "negator_codes", "negated_codes")}}


def case_effect_negated():
    deck = [38339996] * 3 + [73915051] * 7
    sp = spec([32807846], deck=deck, opp_hand=[14558127])
    script = [{"name": "SELECT_IDLECMD", "prefix": "activate:c32807846"},
              {"name": "SELECT_CHAIN", "player": 1,
               "prefix": "chain:0:c14558127"}]
    r, _, _ = drive(sp, script, max_steps=15)
    ev = EV.classify(r.session.events)
    r.close()
    ng = ev["negations"]
    assert ng["effect_negated"] and not ng["activation_negated"]
    assert ng["negator_codes"] == [14558127]
    assert ng["negated_codes"] == [32807846]
    return {"case": "effect_negated", "negations": {
        k: ng[k] for k in ("activation_negated", "effect_negated",
                           "negator_codes", "negated_codes")}}
