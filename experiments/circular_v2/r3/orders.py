"""Action ordering policies for balanced search coverage."""
from ..choice_filter import order_choices


def _norm_label(label):
    prefix = label.split(":", 1)[0]
    code = desc = None
    for part in label.split(":"):
        if part.startswith("c") and part[1:].isdigit():
            code = int(part[1:])
        elif part.startswith("d") and part[1:].isdigit():
            desc = int(part[1:])
    return (prefix, code, desc)


def make_order_fn(name):
    if name in (None, "default"):
        return None
    if name == "natural":
        return lambda legal: list(legal)
    if name == "reverse":
        return lambda legal: list(reversed(order_choices(legal)))
    if name == "label":
        return lambda legal: sorted(legal, key=lambda c: c["label"])
    if name == "rotate":
        cycle = (None, "reverse", "label", "natural")
        state = {"i": 0}

        def rotate(legal):
            mode = cycle[state["i"] % len(cycle)]
            state["i"] += 1
            if mode is None:
                return order_choices(legal)
            if mode == "reverse":
                return list(reversed(order_choices(legal)))
            if mode == "label":
                return sorted(legal, key=lambda c: c["label"])
            return list(legal)
        return rotate
    if name == "novelty":
        seen = set()

        def novelty(legal):
            ranked = []
            for idx, c in enumerate(order_choices(legal)):
                key = _norm_label(c["label"])
                fresh = 0 if key in seen else 1
                ranked.append((-fresh, idx, c))
            ranked.sort(key=lambda x: (x[0], x[1]))
            for _, _, c in ranked:
                seen.add(_norm_label(c["label"]))
            return [c for _, _, c in ranked]
        return novelty
    raise ValueError(f"unknown action order: {name}")
