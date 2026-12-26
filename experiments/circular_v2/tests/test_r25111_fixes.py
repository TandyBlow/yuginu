"""R25.11.1 P3 fixes: sp-once limit, equip state, option intent, extra return."""
from collections import Counter

from experiments.circular_v2.r2510 import equip as EQ
from experiments.circular_v2.r2510 import sp_once as SPO
from experiments.circular_v2.r2510 import state as ST
from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r25111 import probe_lib as PL


def _opts():
    pool, _d, fillers, _df = PL.pool()
    return pool, fillers, {"extra_pool": [2463794, 49867899],
                           "allow_extra": True}


def test_sp_once_blocks_second_special_summon():
    from experiments.circular_v2.r25102 import decks as DK
    from experiments.circular_v2.r25102 import hand_patch as HP
    pool = DK.fresh_pool()
    HP.install()
    fillers = DK.neutral_fillers(pool, 60)
    deck = DK.build_component_deck(pool, counts={60764609: 0},
                                   extra=[2463794], size=40, fillers=fillers)
    opts = HP.hand_opts(deck, [60764609], extra_pool=[2463794],
                        allow_extra=True)
    st = ST.new_state()
    st["grave"][2463794] = 1
    st["sp_used"][2463794] = 1
    mv = {"op": "revive", "from": ["GRAVE"], "to": ["MZONE"],
          "filter": {}, "count": 1, "self": False}
    act = {"eid": "t", "moves": [mv]}
    from experiments.circular_v2.r2510 import forward_move_special as FMS
    got = list(FMS.special_moves(st, {"op": "activate", "card": 46640168},
                                 mv, pool, 46640168, act, opts))
    assert got == []
    st2 = ST.new_state()
    st2["grave"][2463794] = 1
    got2 = list(FMS.special_moves(st2, {"op": "activate", "card": 46640168},
                                  mv, pool, 46640168, act, opts))
    assert len(got2) == 1 and got2[0][0]["sp_used"][2463794] == 1


def test_equip_profile_and_prune():
    pool, _f, opts = _opts()
    st = ST.new_state()
    st["field"][11464648] = 1
    st["szone"][49867899] = 1
    st["flags"]["equips"] = [{"equip": 49867899, "target": 11464648}]
    from experiments.circular_v2.r25102 import capabilities as CAP
    rows = CAP.static_rows(pool, st)
    tags = {t for r in rows for t in r["tags"]}
    assert "protect:target" in tags and "protect:effect" in tags
    st["field"].clear()
    EQ.prune_equips(st)
    assert st["szone"].get(49867899, 0) == 0
    assert st["grave"].get(49867899, 0) == 1
    assert EQ.equips(st) == []


def test_extra_deck_monster_returns_to_extra_not_hand():
    from experiments.circular_v2.r2510 import forward_move_ops as FMO
    st = ST.new_state()
    st["grave"][2463794] = 1
    st["extra_req"][2463794] = 1
    mv = {"op": "to_hand", "from": ["GRAVE"], "to": ["HAND"],
          "filter": {}, "count": 1, "self": False}
    pool, _d, fillers = PL.pool()[0], None, None
    act = {"eid": "t", "moves": [mv]}
    from experiments.circular_v2.r2510 import forward_move_ops
    from experiments.circular_v2.r2510 import forward_move_common as FMC
    out = list(FMO._apply_move(st, {"op": "activate", "card": 46640168},
                               mv, pool, 46640168, act, {}))
    assert len(out) == 1
    ns = out[0][0]
    assert ns["hand"].get(2463794, 0) == 0
    assert ns["extra_req"].get(2463794, 0) == 0


def test_option_intent_maps_strings_conf():
    from experiments.circular_v2.r259 import option_intent as OI
    raw = [{"label": "option:1190"}, {"label": "option:1152"}]
    assert OI.pick_option(raw, "revive")["label"] == "option:1152"
    assert OI.pick_option(raw, "to_hand")["label"] == "option:1190"
    assert OI.pick_option(raw, None) is None
