"""Action-order policies for Round-4 searches."""
import random

from ..choice_filter import order_choices


def _default(legal):
    return order_choices(legal)


def make_order_fn(name, seed=7):
    if name in (None, "default"):
        return _default
    if name == "natural":
        return lambda legal: list(legal)
    if name == "label":
        return lambda legal: sorted(legal, key=lambda c: c["label"])
    if name == "reverse":
        return lambda legal: list(reversed(order_choices(legal)))
    if name == "seeded_random":
        rng = random.Random(seed)

        def seeded(legal):
            out = list(legal)
            rng.shuffle(out)
            return out
        return seeded
    if name == "rotate":
        cycle = (_default, lambda xs: list(reversed(order_choices(xs))),
                 lambda xs: sorted(xs, key=lambda c: c["label"]),
                 lambda xs: list(xs))
        state = {"i": 0}

        def rotate(legal):
            fn = cycle[state["i"] % len(cycle)]
            state["i"] += 1
            return fn(legal)
        return rotate
    raise ValueError(f"unknown action order: {name}")
