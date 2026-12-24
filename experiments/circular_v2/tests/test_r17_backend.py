"""R17 arena backend: state copy, isolation, replay, randomness, resources."""
import pytest

from experiments.circular_v2.r16 import decks
from experiments.circular_v2.r16.battle_cases import make_spec, card
from experiments.circular_v2.r16.battle_helpers import BE, turn2
from experiments.circular_v2.r16.lethal import search_spec
from experiments.circular_v2.r16.turns import prefix_to_turn
from experiments.circular_v2.r17.arena import ArenaRunner, arena_available
from experiments.circular_v2.r17.backend import create_engine, shared_corpus_instance
from experiments.circular_v2.r17.verify_util import diff_walk

pytestmark = pytest.mark.skipif(not arena_available(),
                                reason="R17 arena DLL not built")


@pytest.fixture(scope="module")
def corpus():
    return shared_corpus_instance()


def _three_be():
    sp = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    return sp, turn2(sp)


def _real40(seed=7):
    spec, meta = decks.build_initial_state(
        "experiments/circular_v2/r5_decks/原神.ydk",
        "experiments/circular_v2/r5_decks/耀圣.ydk", seed=seed, self_player=1)
    return spec, meta


def test_restore_save_pop_and_isolation(corpus):
    sp, pre = _three_be()
    eng = create_engine(backend="arena", corpus=corpus)
    st = eng.start(sp, prefix=pre)
    try:
        base_cross = st.cross_digest()
        base_native = st.native_digest()
        legal = st.legal_actions()
        assert len(legal) >= 2
        cp = st.save()
        st.apply(legal[0]["label"])
        assert st.cross_digest() != base_cross
        st.restore(cp)
        assert st.cross_digest() == base_cross
        assert st.native_digest() == base_native
        st.apply(legal[1]["label"])
        d1 = st.cross_digest()
        st.restore(cp)
        assert st.cross_digest() == base_cross
        st.pop(cp)
        assert st.cross_digest() == base_cross
        assert st.runner.arena.depth() == 0
        assert st.runner.arena.self_check() == 0
        assert not st.runner.arena.poisoned()
    finally:
        st.close()
        eng.close()


def test_fork_children_are_isolated(corpus):
    sp, pre = _three_be()
    eng = create_engine(backend="arena", corpus=corpus)
    st = eng.start(sp, prefix=pre)
    try:
        base = st.cross_digest()
        legal = st.legal_actions()
        ca = st.fork()
        cb = st.fork()
        ca.apply(legal[0]["label"])
        cb.apply(legal[1]["label"])
        assert st.cross_digest() == base
        da, db = ca.cross_digest(), cb.cross_digest()
        ca.close()
        assert cb.cross_digest() == db
        assert st.cross_digest() == base
        cb.close()
    finally:
        st.close()
        eng.close()


def test_randomness_deck_order_and_differential_real40(corpus):
    spec, _meta = _real40(7)
    rec = diff_walk(corpus, "r17_real40_diff", spec, max_prompts=25)
    assert rec["ok"], rec.get("mismatch")
    assert rec["steps"] > 0


def test_native_digest_real40_and_arena_search(corpus):
    spec, _meta = _real40(7)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    assert adv["status"] == "OK"
    r = ArenaRunner(spec, corpus=corpus, extended=True,
                    prefix=adv["prefix"])
    try:
        for _ in range(20):
            d = r.digest()
            assert len(d) == 136
        assert r.arena.self_check() == 0
    finally:
        r.close()
    res = search_spec(spec, prefix=adv["prefix"], player=1, search_budget=10,
                      backend="arena", algo="opt", corpus=corpus,
                      information_mode="perfect_info", max_prompts=200)
    assert res["status"] in ("BUDGET_EXHAUSTED", "RAW_FOUND", "PROVEN_NO_LETHAL")
    assert res["conditions"]["error"] is None


def test_search_route_consistency_replay_vs_arena(corpus):
    sp, pre = _three_be()
    a = search_spec(sp, prefix=pre, player=1, search_budget=200,
                    backend="replay", algo="baseline", corpus=corpus,
                    information_mode="public_info", max_prompts=300)
    b = search_spec(sp, prefix=pre, player=1, search_budget=200,
                    backend="arena", algo="opt", corpus=corpus,
                    information_mode="perfect_info", max_prompts=300)
    assert a["status"] == b["status"] == "RAW_FOUND"
    assert [x["label"] for x in a["route"]] == [x["label"] for x in b["route"]]
    assert a["search"]["decision_expansions"] == b["search"]["decision_expansions"]


def test_time_limit_marks_budget_exhausted(corpus):
    sp = make_spec(mzone=[card(BE, 1, 0), card(BE, 1, 1)])
    pre = turn2(sp)
    res = search_spec(sp, prefix=pre, player=1, search_budget=10**6,
                      backend="arena", algo="opt", corpus=corpus,
                      time_limit=0.0001, max_prompts=300)
    assert res["status"] == "BUDGET_EXHAUSTED"
    assert res["conditions"]["time_exhausted"] is True


def test_native_resource_release_and_capabilities(corpus):
    sp, pre = _three_be()
    eng = create_engine(backend="arena", corpus=corpus)
    cap = eng.capabilities()
    assert cap["save_restore"] and cap["native_checkpoint"]
    assert cap["deterministic"] and isinstance(cap["fallback_log"], list)
    for _ in range(5):
        r = ArenaRunner(sp, corpus=corpus, extended=True, prefix=pre)
        arena = r.arena
        assert arena.depth() == 0 and not arena.poisoned()
        r.close()
        assert arena.closed
    eng.close()
