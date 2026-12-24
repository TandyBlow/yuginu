"""Digest audit sample for P0-B restore verification."""
import copy

from ..r16 import decks
from ..r16.state_hash import state_digest
from ..r16.turns import prefix_to_turn
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r17.real_search import GROUPS
from . import info as I


def _audit_sample(digests):
    spec, _ = decks.build_initial_state(GROUPS["A_zhanji_vs_yaosheng"][0],
                                        GROUPS["A_zhanji_vs_yaosheng"][1],
                                        seed=7, self_player=1)
    corpus = shared_corpus_instance()
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=adv["prefix"], stop_gc=True)
    try:
        snap = r.snapshot2()
        obs = I.public_observation(snap, 1)
        native = r.digest().hex()
        base_full = state_digest(snap)
        pub = I.public_digest(obs)
        snap2 = copy.deepcopy(snap)
        snap2["zones"]["0"]["hand"][0]["code"] = 99999999
        pub_diff = I.public_digest(I.public_observation(snap2, 1)) != pub
        snap3 = copy.deepcopy(snap)
        snap3["dyn_effects"] = {"probe": [1]}
        sm_full = state_digest(snap3) != base_full
        sm_pub = I.public_digest(I.public_observation(snap3, 1)) != pub
        sm_native = I.native_plus_sm_digest(native, snap3) != \
            I.native_plus_sm_digest(native, snap)
        own = obs["zones"]["1"]
        own_visible = all(c.get("code") for c in own.get("extra", []))
        digests["digest_audit"] = {
            "native_len": len(native) // 2,
            "native_hex_sample": native[:32],
            "full_digest": base_full,
            "public_digest": pub,
            "hidden_hand_change_leaks_public": pub_diff,
            "sm_change_reflected_full": sm_full,
            "sm_change_reflected_public": sm_pub,
            "native_plus_sm_detect_sm_change": sm_native,
            "own_extra_codes_visible": own_visible,
            "public_has_sm_digest": "sm_digest" in obs,
        }
    finally:
        r.close()
