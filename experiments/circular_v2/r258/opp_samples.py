"""Opponent opening samples: natural random and specified categories."""
import random
from collections import Counter

from experiments.circular_v2.r258 import paths as P
from experiments.circular_v2.r258 import routes as R
from experiments.circular_v2.r5 import specs as SP

DEAD_PROBE = 83764718  # no GY target at start; probe filler only


def load_env(env):
    return P.read_ydk(P.ENV_DECKS[env])


def natural_samples(env, n=100, seed0=50000):
    yd = load_env(env)
    main, extra = list(yd["main"]), list(yd["extra"])
    out, seen = [], set()
    seed = int(seed0)
    while len(out) < int(n):
        arr = list(main)
        random.Random(seed).shuffle(arr)
        hand = arr[:5]
        sig = tuple(sorted(hand))
        if sig in seen:
            seed += 1
            continue
        seen.add(sig)
        out.append({"env": env, "kind": "natural", "category": "natural_random",
                    "seed": seed, "hand": hand, "deck_remainder": arr[5:],
                    "extra": extra, "provenance": "seed_shuffle"})
        seed += 1
    return out


def spec_for(sample, our_hand, our_deck, our_extra=(), opp_seed=None,
             our_seed=None):
    yd = load_env(sample["env"])
    seed = int(sample["seed"] if our_seed is None else our_seed)
    osp = int(sample["seed"] + 333 if opp_seed is None else opp_seed)
    spec = SP.make_spec(list(our_hand), list(our_deck), list(our_extra),
                        opp_deck=yd, seed=seed, opp_hand=list(sample["hand"]),
                        opp_seed=osp, first_player=1, name="r258_" + sample["env"])
    return spec


def _probe_single(env, cid, seed=71001):
    yd = load_env(env)
    spec = SP.make_spec([DEAD_PROBE] * 5, [DEAD_PROBE] * 35, [],
                        opp_deck=yd, seed=seed, opp_hand=[int(cid)] + [DEAD_PROBE] * 4,
                        opp_seed=seed + 17, first_player=1, name="r258_probe")
    route = R.drive_route(spec, watch_cids=(), record_all_windows=False,
                          collect_actions=True)
    labels = [str(a.get("label")) for a in (route.get("actions") or [])
              if a.get("player") == 0]
    final = route["final_public"]
    summons = route["events_summary"]["summons"]
    starts = bool(final["opp_mzone"] or final["opp_extra_faceup"] or summons)
    normal = any(l.startswith("summon:c%d" % int(cid)) for l in labels)
    gy = any(x.get("location") == 16
             for x in route["events_summary"].get("chain_activates") or ())
    return {"cid": int(cid), "starts": starts, "normal_used": normal,
            "gy_activated": gy, "monsters": len(final["opp_mzone"]),
            "final_field": final["opp_mzone"],
            "summons": len(summons), "steps": route["steps"],
            "truncated": route["truncated"]}


def discover(env, force=False):
    cache = P.OUT / "cache" / ("opp_discovery_%s.json" % env)
    if cache.exists() and not force:
        return P.read_json(cache)
    yd = load_env(env)
    uniq = []
    for c in yd["main"]:
        if int(c) not in uniq:
            uniq.append(int(c))
    info = {}
    for cid in uniq:
        info[str(cid)] = _probe_single(env, cid)
    doc = {"schema": "r258_opp_discovery_v1", "env": env, "cards": info,
           "unique_cards": len(uniq)}
    P.write_json(cache, doc)
    return doc


def _fill_hand(main, core, nonstarters):
    rem = Counter(main)
    hand = []
    for c in core:
        if rem[c] <= 0:
            return None
        rem[c] -= 1
        hand.append(int(c))
    fillers = sorted(nonstarters, key=lambda c: (-rem.get(c, 0), c))
    fi = 0
    while len(hand) < 5:
        if not fillers:
            return None
        c = fillers[fi % len(fillers)]
        fi += 1
        if rem.get(c, 0) <= 0:
            if all(rem.get(x, 0) <= 0 for x in fillers):
                return None
            continue
        rem[c] -= 1
        hand.append(int(c))
    return hand


def specified_samples(env, natural_check=None):
    yd = load_env(env)
    main = list(yd["main"])
    disc = discover(env)["cards"]
    starters = [int(c) for c, v in disc.items() if v["starts"]]
    normal_st = [int(c) for c in starters
                 if disc[str(c)]["normal_used"]]
    special_st = [c for c in starters if c not in normal_st]
    nonstarters = [int(c) for c, v in disc.items() if not v["starts"]]
    if not nonstarters:
        nonstarters = list({int(c) for c in main})
    out = []
    def add(cat, core, prov, **kw):
        hand = _fill_hand(main, core, nonstarters)
        if hand is None:
            return None
        s = {"env": env, "kind": "specified", "category": cat,
             "seed": 80000 + len(out), "hand": hand,
             "extra": list(yd["extra"]),
             "core": [int(x) for x in core],
             "provenance": prov, **kw}
        out.append(s)
        return s
    if normal_st:
        add("one_card_starter", [normal_st[0]],
            "engine single-card probe: normal summon starts")
    if special_st:
        add("one_card_starter", [special_st[0]],
            "engine single-card probe: special summon starts")
    if len(starters) >= 2:
        add("multiple_entries", starters[:2],
            "two engine-discovered single-card starters in one hand")
    if len(normal_st) >= 2:
        add("resource_conflict", normal_st[:2],
            "two normal-summon starters share one normal summon")
    if starters and nonstarters:
        for ns in nonstarters[:6]:
            sample_probe = {"env": env, "seed": 81000 + len(out),
                            "hand": _fill_hand(main, [starters[0], ns],
                                               nonstarters) or []}
            if len(sample_probe["hand"]) != 5:
                continue
            sp = spec_for(sample_probe, [DEAD_PROBE] * 5, [DEAD_PROBE] * 35)
            route = R.drive_route(sp, record_all_windows=False,
                                  collect_actions=True)
            if route["final_public"]["opp_mzone"]:
                add("starter_extender", [starters[0], ns],
                    "engine pair probe starts with starter+second card; "
                    "final_monsters=%d" % len(route["final_public"]["opp_mzone"]))
                break
    for i, a in enumerate(nonstarters[:8]):
        for b in nonstarters[i + 1:i + 5]:
            if a == b:
                continue
            cand = _fill_hand(main, [a, b], nonstarters)
            if cand is None:
                continue
            sp = spec_for({"env": env, "seed": 82000 + i, "hand": cand},
                          [DEAD_PROBE] * 5, [DEAD_PROBE] * 35)
            route = R.drive_route(sp, record_all_windows=False,
                                  collect_actions=True)
            if route["final_public"]["opp_mzone"] or \
                    route["final_public"]["opp_extra_faceup"]:
                add("pseudo_one_or_two_card", [a, b],
                    "neither card starts alone; pair route starts")
                break
        if any(x["category"] == "pseudo_one_or_two_card" for x in out):
            break
    gy_cards = [int(c) for c, v in disc.items() if v["gy_activated"]]
    if gy_cards:
        add("gy_dependent", [gy_cards[0]],
            "single-card probe shows GY-location activation")
    if natural_check:
        for cat, pred in natural_check:
            pass
    return out
