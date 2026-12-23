"""Deck-swap and marginal reference construction helpers for R10 exchange."""
from collections import Counter

from . import metrics

FOCUS = [
    (24092792, "红阵_third"), (64491754, "绿阵_third"),
    (85976588, "小黄_third"), (12375297, "小鸡_third"),
    (56651978, "小绿_third"), (97556336, "无垢者_second"),
    (13597785, "小红_third"), (10266279, "狱神影精_first"),
    (70488851, "混绝狱神_first"), (25661743, "绝解狱神门_first"),
    (59581480, "小蓝_third"),
]
FOCUS_CODES = [c for c, _ in FOCUS]

_EV = {}
_GLOBAL = {}


def init_worker():
    from . import loader
    w = loader.load_world(apply_semantics=True, include_r10=True)
    _GLOBAL["w"] = w
    _EV["cand"] = metrics.MetricEvaluator(w, extra_codes=w["extra"])
    _EV["orig"] = metrics.MetricEvaluator(w, extra_codes=w["original_extra"])


def flatten_metrics(m):
    out = {}
    for k, v in m.items():
        if k == "hand_loss_detail":
            continue
        if isinstance(v, dict) and "probability" in v:
            out[k] = float(v["probability"])
        elif k == "starter_strip_recovery":
            out[k] = v.get("min_conditional")
        elif isinstance(v, dict) and "percent" in v:
            out[k] = float(v["percent"]) / 100.0
        else:
            out[k] = v
    return out


def eval_tuple(task):
    deck_tuple, orig_flag = task
    deck = dict(deck_tuple)
    ev = _EV["orig"] if orig_flag else _EV["cand"]
    m = ev.compute(deck, include_hand_loss=True, ks=(1,))
    return task, flatten_metrics(m)


def swap(deck, add, remove):
    d = Counter({int(k): int(v) for k, v in deck.items()})
    if d.get(remove, 0) <= 0 or add == remove or d.get(add, 0) >= 3:
        return None
    d[remove] -= 1
    if d[remove] == 0:
        del d[remove]
    d[add] += 1
    return {int(k): int(v) for k, v in sorted(d.items())}


def build_ref(deck, focus, k):
    d = Counter({int(x): int(v) for x, v in deck.items()})
    n = d.get(focus, 0)
    release = {}
    if n > k:
        need = n - k
        d[focus] = k
        for c in sorted(set(d) | {focus}):
            if c == focus:
                continue
            if c not in d:
                continue
            space = 3 - d.get(c, 0)
            take = min(space, need)
            if take > 0:
                d[c] += take
                release[str(c)] = release.get(str(c), 0) + take
                need -= take
            if need == 0:
                break
        if need > 0:
            return None, release
    elif n < k:
        need = k - n
        d[focus] = k
        for c in sorted(d):
            if c == focus:
                continue
            take = min(d.get(c, 0), need)
            if take > 0:
                d[c] -= take
                release[str(c)] = release.get(str(c), 0) - take
                need -= take
            if need == 0:
                break
        if need > 0:
            return None, release
    out = {int(c): int(v) for c, v in d.items() if v > 0}
    return out, release


def deck_key(deck):
    return tuple(sorted((int(c), int(v)) for c, v in deck.items() if v > 0))
