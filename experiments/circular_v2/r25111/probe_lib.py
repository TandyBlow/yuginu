"""Shared probing helpers for R25.11.1."""
import numpy as np

from experiments.circular_v2.r2511 import constants as K


def pool():
    from experiments.circular_v2.r2511 import routes as R
    return R._fresh_pool()


def build_deck(pool, vec, fillers):
    from experiments.circular_v2.r25102 import decks as DK
    counts = {int(c): int(x) for c, x in zip(K.COMPONENTS, vec) if x > 0}
    return DK.build_component_deck(pool, counts=counts,
                                   extra=list(K.EXTRA_FIXED), size=40,
                                   fillers=fillers)


def load_arrays():
    from experiments.circular_v2.r25111 import paths as P
    z = np.load(P.OUT.parent / "r2511_results" /
                "count_enumeration_strict_arrays.npz")
    meta = P.read_json(P.OUT.parent / "r2511_results" /
                       "count_enumeration_strict_summary.json")
    return z["P_U"].astype(float), z["P_L"].astype(float), z["vecs"], \
        meta["conditions"]
