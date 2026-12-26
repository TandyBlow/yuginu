"""Real-engine probes for handtrap validation samples."""
from collections import Counter

from experiments.circular_v2.r258 import engine as E, paths as P
from experiments.circular_v2.r5 import specs as SP
from experiments.circular_v2.r18 import ordering as O, info as INFO

NORMAL_FILLER = 89631139


def _yaosheng_extra():
    return P.read_ydk(P.YAOSHENG_YDK)["extra"][0]


def make_probe_spec(hand, opp_seed, mzone=(), grave=(), extra=(),
                    deck_cards=()):
    opp = P.read_ydk(P.YAOSHENG_YDK)
    remain = max(1, 40 - len(hand) - len(mzone) - len(grave))
    deck = list(deck_cards)[:remain]
    deck += [NORMAL_FILLER] * max(0, remain - len(deck))
    spec = SP.make_spec(list(hand), deck, list(extra), opp_deck=opp,
                        opp_seed=int(opp_seed), first_player=1,
                        name="r258_ht_probe")
    spec["mzone"] = [dict(e) for e in mzone]
    spec["grave"] = list(grave)
    return spec


def _pass_choice(legal):
    for pref in ("no_chain", "no:", "cancel", "no", "finish"):
        for c in legal:
            lab = str(c.get("label"))
            if lab == pref or lab.startswith(pref + ":"):
                return c
    return legal[0] if legal else None


def scan_route(spec, watch_cids, max_steps=350):
    r = E.open_arena(spec)
    windows = offered = 0
    hit_labels = Counter()
    events = Counter()
    steps = 0
    reason = "max_steps"
    try:
        while r.at_prompt() and steps < max_steps:
            snap = r.snapshot2()
            if snap.get("turn_player") == spec.get("self_player"):
                reason = "turn_switched"
                break
            p = r.prompt()
            legal, _ = E.choices(r)
            pl = p.get("player")
            if pl == 0:
                obs = INFO.public_observation(snap, 0)
                ordered = O.order_choices(p, legal, obs, 0)
                ch = ordered[0] if ordered else (legal[0] if legal else None)
            else:
                windows += 1
                for c in legal:
                    lab = str(c.get("label"))
                    for cid in watch_cids:
                        if f"c{cid}" in lab:
                            offered += 1
                            hit_labels[lab] += 1
                ch = _pass_choice(legal)
            if ch is None:
                reason = "no_legal_choice"
                break
            E.respond(r, ch)
            steps += 1
        for e in r.session.events:
            events[str(e.get("kind"))] += 1
        final, _ = E.snapshot(r)
    finally:
        r.close()
    return {"windows": windows, "offered": offered,
            "labels": dict(hit_labels.most_common(8)),
            "steps": steps, "stop": reason, "events": dict(events),
            "final_turn_player": final.get("active")}


def probe_card(cid, seeds=(1, 2, 3), extra=None):
    extra = [_yaosheng_extra()] if extra is None else list(extra)
    runs = []
    for s in seeds:
        spec = make_probe_spec([cid] + [NORMAL_FILLER] * 4,
                               opp_seed=90000 + s, extra=extra)
        rec = scan_route(spec, [int(cid)])
        rec["seed"] = s
        runs.append(rec)
    return {"cid": int(cid),
            "windows": sum(x["windows"] for x in runs),
            "offered": sum(x["offered"] for x in runs),
            "runs": runs}


def probe_setup(cid, mzone=(), grave=(), seeds=(1, 2), extra=None,
                deck_cards=()):
    extra = [_yaosheng_extra()] if extra is None else list(extra)
    runs = []
    for s in seeds:
        spec = make_probe_spec([cid] + [NORMAL_FILLER] * 4,
                               opp_seed=90000 + s, mzone=mzone, grave=grave,
                               extra=extra, deck_cards=deck_cards)
        rec = scan_route(spec, [int(cid)])
        rec["seed"] = s
        runs.append(rec)
    return {"cid": int(cid),
            "windows": sum(x["windows"] for x in runs),
            "offered": sum(x["offered"] for x in runs),
            "runs": runs}
