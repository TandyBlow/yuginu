"""Option ordering for R22 exploration modes E0-E7."""
import hashlib
import random

from ..r16.search_core import _do
from ..r18 import ordering as O
from . import novelty as NV
from . import state_view as SV


def _peek_sig(r, ch, p, viewer):
    cp = r.save()
    try:
        _, rt = _do(r, ch, p)
        if rt:
            return None
        sig = SV.state_sig(SV.compact_state(r.snapshot2(), viewer))
        ev = getattr(r, "ev", {}) or {}
        pn = (ev.get("prompt") or {}).get("name") \
            if isinstance(ev, dict) else None
        return f"{sig}:{pn}"
    finally:
        r.restore(cp)
        r.pop(cp)


def order_options(mode, p, legal, r, viewer, ctx, obs, rng, bank,
                  seen_sigs):
    m = mode.upper()
    if m == "E0":
        opts = list(legal)
        rng.shuffle(opts)
        return opts
    if m == "E2":
        try:
            return list(O.order_choices(p, legal, obs, viewer, ctx))
        except Exception:
            return list(legal)
    targets = bank.get("targets") or set()
    h1_rank = {}
    if m == "E7":
        try:
            h1 = list(O.order_choices(p, legal, obs, viewer, ctx))
            h1_rank = {id(c): i for i, c in enumerate(h1)}
        except Exception:
            h1_rank = {}
    scored = []
    for i, ch in enumerate(legal):
        nf = NV.base_scores(ch, p, ctx, targets=targets, bank=bank)
        score = 0.0
        if m in ("E3", "E7"):
            cs = _peek_sig(r, ch, p, viewer)
            if cs is not None and cs not in bank.get("states", set()) and \
                    cs not in seen_sigs:
                score += 2.0
        if m in ("E4", "E7") and nf["effect_new"]:
            score += 2.0
        if m in ("E5", "E6", "E7") and nf["transition_new"]:
            score += 1.5 if m != "E6" else 1.0
        if m == "E6" and nf["target_hit"]:
            score += 3.0
        if m == "E6" and not nf["target_hit"] and not nf["transition_new"]:
            score -= 0.5
        if m == "E7":
            rk = h1_rank.get(id(ch), len(legal))
            score += 0.5 * (1.0 - rk / max(1, len(legal)))
        scored.append((-score, i, ch))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [ch for _, _, ch in scored]


def mode_seed(mode, seed, node):
    s = f"{mode}:{seed}:{node}".encode()
    return int(hashlib.sha256(s).hexdigest()[:12], 16)


def make_rng(mode, seed):
    return random.Random(mode_seed(mode, seed, 0))
