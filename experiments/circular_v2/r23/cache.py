"""Incremental role cache and optional multiprocessing helper."""
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor

from . import decks as DK
from . import paths


def _key(deck, depth, budget, choice_cap):
    deck_hash = hashlib.sha256(
        json.dumps({"main": deck.get("main"), "extra": deck.get("extra")},
                   sort_keys=True).encode()).hexdigest()[:16]
    return "roles_%s_d%s_b%s_c%s" % (deck_hash, depth, budget, choice_cap)


def _brief(r):
    return {
        "card": r.get("card"), "name": r.get("name"), "deck": r.get("deck"),
        "identity": r.get("identity"), "roles": r.get("roles"),
        "role_names": r.get("role_names"), "starter": r.get("starter"),
        "extender": r.get("extender"),
        "starter_extender": r.get("starter_extender"),
        "contexts": {k: {"effective": v.get("effective"),
                         "effective_using_card": v.get("effective_using_card"),
                         "metrics": v.get("metrics"),
                         "budget_exhausted": v.get("budget_exhausted"),
                         "depth_exhausted": v.get("depth_exhausted"),
                         "nodes": v.get("nodes"),
                         "trace": (v.get("trace") or [])[:6]}
                     for k, v in (r.get("contexts") or {}).items()},
        "counterexamples": r.get("counterexamples"),
        "overall_status": r.get("overall_status"),
        "semantic_status": r.get("semantic_status"),
        "indexed": r.get("indexed"), "v2_present": r.get("v2_present"),
        "unmodeled": r.get("unmodeled"),
        "unknown_triggers": r.get("unknown_triggers"),
        "unknown_note": r.get("unknown_note"),
    }


def _worker(args):
    cid, deck, depth, budget, choice_cap = args
    from . import roles as RL
    return _brief(RL.analyze_card(cid, deck=deck, depth=depth,
                                  budget=budget, choice_cap=choice_cap))


def compute_roles(deck_name, deck, cards, depth=4, budget=260,
                  choice_cap=4, jobs=1, use_cache=True):
    key = _key(deck, depth, budget, choice_cap)
    cp = paths.CACHE / (key + ".json")
    cached = {}
    if use_cache and cp.exists():
        try:
            cached = json.loads(cp.read_text(encoding="utf-8"))
        except Exception:
            cached = {}
    todo = [int(c) for c in cards if str(c) not in cached]
    if todo:
        if jobs > 1:
            with ProcessPoolExecutor(max_workers=int(jobs)) as ex:
                got = list(ex.map(_worker, [(c, deck, depth, budget,
                                             choice_cap) for c in todo]))
        else:
            got = [_worker((c, deck, depth, budget, choice_cap))
                   for c in todo]
        for g in got:
            cached[str(g["card"])] = g
        if use_cache:
            paths.ensure(paths.CACHE)
            paths.write_json(cp, cached)
    return {str(int(c)): cached[str(int(c))] for c in cards}
