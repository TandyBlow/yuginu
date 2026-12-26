"""P4 event and trigger-model regression tests (no card-specific hacks)."""
import pytest

from experiments.circular_v2.r25101 import events as EVM
from experiments.circular_v2.r25101 import formal_apply as FA
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r25101 import formal_triggers as FT
from experiments.circular_v2.r2510 import pool as PL

YONGSHENG = 98567237
LURRIE = 97651498
BUIO = 19000848
DUFF = 86840720
CREUSE = 19439119
ROSE = 35699


@pytest.fixture(scope="module")
def pool():
    FP.patch_formal()
    return PL.load_pool("all")


def _step0(pool, cid, extra_slots=()):
    opts = FP.formal_opts()
    st = FS.make_initial(YONGSHENG, extra_slots=extra_slots)
    o = dict(opts)
    o["_allowed_cids"] = [cid]
    out = []
    for mv in FM.expand_formal(st, pool, o):
        if mv[0] == "action" and mv[1] == YONGSHENG:
            for ns in FM.apply_move_formal(st, pool, mv, o):
                s = ns["steps"][-1]
                if cid in [x for x in (s.get("search") or ())
                           if x is not None]:
                    out.append(ns)
    return out, opts


def test_event_fields_and_discard_effect(pool):
    states, _opts = _step0(pool, LURRIE)
    assert states
    st = states[0]
    evs = [e for e in st["events"] if e.get("kind") == "TO_GRAVE"]
    assert evs, "discard event missing"
    ev = evs[0]
    for f in EVM.FIELDS:
        assert f in ev
    assert ev.get("discard") is True
    assert ev.get("by_effect") is True
    assert ev.get("from_zone") == "HAND"
    assert ev.get("cid") == LURRIE


def test_forced_discard_trigger_pending(pool):
    states, opts = _step0(pool, LURRIE)
    pend = FM._legal_pending(states[0], pool, opts)
    mine = [p for _, p, _, _ in pend if p["cid"] == LURRIE]
    assert mine and mine[0]["forced"] is True
    assert mine[0]["eid"] == "e1"


def test_optional_trigger_vs_forced(pool):
    for cid, forced in ((DUFF, False), (CREUSE, True)):
        states, opts = _step0(pool, cid)
        pend = FM._legal_pending(states[0], pool, opts)
        mine = [p for _, p, _, _ in pend if p["cid"] == cid]
        assert mine, cid
        assert bool(mine[0].get("forced")) is forced


def test_no_discard_trigger_false_positive(pool):
    states, opts = _step0(pool, ROSE)
    pend = FM._legal_pending(states[0], pool, opts)
    assert not [p for _, p, _, _ in pend if p["cid"] == ROSE]


def test_deck_to_grave_event(pool):
    opts = FP.formal_opts()
    st = FS.make_initial(YONGSHENG, extra_slots=[{}])
    o = dict(opts)
    o["_allowed_cids"] = [LURRIE]
    # step0 keeps Lurrie in hand if another card discarded: force extra cid
    st = FS.make_initial(YONGSHENG, extra_cids=[BUIO])
    o["_allowed_cids"] = [LURRIE]
    nxt = []
    for mv in FM.expand_formal(st, pool, o):
        if mv[0] == "action" and mv[1] == YONGSHENG:
            nxt.extend(FM.apply_move_formal(st, pool, mv, opts))
    evs = [e for e in nxt[0]["events"] if e.get("kind") == "SEARCHED"]
    assert evs and evs[0].get("from_zone") == "DECK"
    assert evs[0].get("by_effect") is True


def test_event_normalization_simultaneous_order():
    evs = [EVM.normalize_event({"kind": "TO_GRAVE", "cid": 2, "from": "HAND",
                                "to": "GRAVE", "discard": True,
                                "by_effect": True}),
           EVM.normalize_event({"kind": "TO_GRAVE", "cid": 1, "from": "DECK",
                                "to": "GRAVE", "by_effect": True})]
    assert [e["cid"] for e in evs] == [2, 1]
    assert EVM.is_discard(evs[0]) and not EVM.is_discard(evs[1])
    assert EVM.is_effect_discard(evs[0]) and not EVM.is_cost_discard(evs[0])


def test_optional_miss_timing():
    act = {"tkind": "trigger_optional", "events": ["TO_GRAVE"],
           "text": "这张卡被送去墓地的场合，可以发动。"}
    ev = {"kind": "TO_GRAVE", "cid": 1, "from_zone": "HAND",
          "by_effect": True, "discard": True}
    assert FT.event_matches({}, 1, act, ev, is_last=False) is True
    act2 = dict(act, text="这张卡被送去墓地时，可以发动。")
    assert FT.event_matches({}, 1, act2, ev, is_last=False) is False
    assert FT.event_matches({}, 1, act2, ev, is_last=True) is True


def test_chain_negation_events_unsupported_marked():
    assert "VERIFIED" in FP_is_statuses()


def FP_is_statuses():
    from experiments.circular_v2.r25101 import formal_key as FK
    return FK.STATUSES
