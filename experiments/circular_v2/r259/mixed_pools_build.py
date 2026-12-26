"""Deterministic mixed/heldout/all pool builders (split from mixed_pools)."""
import hashlib
import json
import random

from experiments.circular_v2.r251 import cards as C

from . import paths as P
from .mixed_const import (GENERIC_ST, HANDTRAPS, HELDOUT_DECKS, SIZES)
from .mixed_master import _deck_paths, _h, master

__all__ = ["build_pool", "build_heldout", "build_all_pool", "_classify"]


def _classify(prov, main_decks, extra_decks, decks):
    main, extra = [], []
    for cid in prov:
        if C.is_extra(cid):
            extra.append(cid)
        else:
            main.append(cid)
    return sorted(main, key=int), sorted(extra, key=int)


def build_pool(size, seed=259, master_doc=None):
    """Deterministic stratified sample of given size; labels stripped."""
    md = master_doc or master()
    prov, main_decks, extra_decks = md["prov"], md["main_decks"], md["extra_decks"]
    decks = [d for d in _deck_paths() if d not in HELDOUT_DECKS]
    mains, extras = _classify(prov, main_decks, extra_decks, decks)
    rng = random.Random(int(seed) * 1000 + int(size))
    extra_q = min(len(extras), max(5, int(round(size * 0.18))))
    main_q = size - extra_q
    by_deck = {d: [] for d in decks}
    for cid in mains:
        src = prov.get(cid) or ""
        for d in decks:
            if (src == "deck:%s:main" % d or d in main_decks.get(cid, ())):
                by_deck[d].append(cid)
    for d in decks:
        by_deck[d].sort(key=lambda c: _h(seed, size, "dm", d, c))
    real_quota = main_q if size >= 500 else int(round(main_q * 0.55))
    picked_main, seen = [], set()
    if size >= 500:
        for d in decks:
            for cid in by_deck[d]:
                if cid not in seen:
                    seen.add(cid)
                    picked_main.append(cid)
        for cid in mains:
            if len(picked_main) >= real_quota:
                break
            if cid not in seen and not (prov.get(cid) or "").startswith(
                    "db_distractor"):
                seen.add(cid)
                picked_main.append(cid)
    else:
        per = max(2, real_quota // len(decks))
        order = decks[:]
        rng.shuffle(order)
        for d in order:
            take = 0
            for cid in by_deck[d]:
                if take >= per or len(picked_main) >= real_quota:
                    break
                if cid not in seen:
                    seen.add(cid)
                    picked_main.append(cid)
                    take += 1
        for cid in GENERIC_ST + HANDTRAPS:
            if len(picked_main) >= real_quota + 6:
                break
            if cid in mains and cid not in seen:
                seen.add(cid)
                picked_main.append(cid)
    rest = [c for c in mains if c not in seen]
    rng.shuffle(rest)
    for cid in rest:
        if len(picked_main) >= main_q:
            break
        seen.add(cid)
        picked_main.append(cid)
    picked_main = picked_main[:main_q]
    dex = sorted(extras, key=lambda c: _h(seed, size, "dx", c))
    real_ex = [c for c in dex if (prov.get(c) or "").startswith("deck:")]
    other_ex = [c for c in dex if c not in set(real_ex)]
    picked_extra = []
    for bucket, quota in ((real_ex, int(round(extra_q * 0.7))),
                          (other_ex, extra_q)):
        if len(picked_extra) >= extra_q:
            break
        rng.shuffle(bucket)
        for cid in bucket:
            if len(picked_extra) >= extra_q or len(picked_extra) >= quota + (
                    extra_q if bucket is other_ex else 0):
                break
            if cid not in picked_extra:
                picked_extra.append(cid)
    picked_main = sorted(set(picked_main), key=lambda c: _h(seed, size, "sh", c))
    picked_extra = sorted(set(picked_extra), key=lambda c: _h(seed, size, "sh", c))
    name = "mixed_%d" % int(size)
    doc = {"schema": "r259_pool_v1", "name": name, "seed": int(seed),
           "size": len(picked_main) + len(picked_extra),
           "main_cids": picked_main, "extra_cids": picked_extra,
           "main_count": len(picked_main),
           "extra_count": len(picked_extra),
           "sha256": hashlib.sha256(json.dumps(
               [picked_main, picked_extra]).encode()).hexdigest()}
    prov_doc = {
        "pool": name, "seed": int(seed),
        "held_out_decks": list(HELDOUT_DECKS),
        "working_decks": decks,
        "strata": {
            "real_deck_main": sum(1 for c in picked_main
                                  if (prov.get(c) or "").startswith("deck:")),
            "real_deck_extra": sum(1 for c in picked_extra
                                   if (prov.get(c) or "").startswith("deck:")),
            "curated": sum(1 for c in picked_main + picked_extra
                           if (prov.get(c) or "").startswith("curated:")),
            "prior_pool": sum(1 for c in picked_main + picked_extra
                              if "pool" in (prov.get(c) or "")),
            "db_distractor": sum(1 for c in picked_main + picked_extra
                                 if (prov.get(c) or "").startswith("db_")),
        },
        "sources": {str(c): prov.get(c) for c in picked_main + picked_extra},
        "selection": "seeded stratified shuffle; labels removed from pool file",
    }
    return doc, prov_doc


def build_heldout(seed=259, size=260):
    md = master()
    prov = md["prov"]
    held = set()
    decks = _deck_paths()
    for name in HELDOUT_DECKS:
        if name not in decks:
            continue
        yd = P.read_ydk(decks[name])
        held |= set(int(c) for c in yd["main"] + yd["extra"])
    main_c = [c for c in held if not C.is_extra(c)]
    extra_c = [c for c in held if C.is_extra(c)]
    rng = random.Random(int(seed) * 777 + int(size))
    fill = [c for c in prov if int(c) not in held and not C.is_extra(c)]
    fill.sort(key=lambda c: _h(seed, "heldout", c))
    rng.shuffle(fill)
    main_c = sorted(set(main_c) | set(GENERIC_ST) | set(HANDTRAPS))
    need = size - len(main_c) - len(extra_c)
    main_c = main_c + [int(c) for c in fill[:max(0, need)]]
    main_c = sorted(set(main_c), key=lambda c: _h(seed, "ho", c))
    doc = {"schema": "r259_pool_v1", "name": "heldout", "seed": int(seed),
           "size": len(main_c) + len(extra_c),
           "main_cids": main_c, "extra_cids": sorted(extra_c),
           "main_count": len(main_c), "extra_count": len(extra_c),
           "sha256": hashlib.sha256(json.dumps(
               [main_c, sorted(extra_c)]).encode()).hexdigest()}
    prov_doc = {"pool": "heldout", "held_out_decks": list(HELDOUT_DECKS),
                "sources": {str(c): prov.get(c) or "heldout_deck"
                            for c in main_c + sorted(extra_c)}}
    return doc, prov_doc


def build_all_pool(seed=259):
    md = master()
    prov = md["prov"]
    mains, extras = _classify(prov, md["main_decks"], md["extra_decks"],
                              _deck_paths())
    mains = sorted(mains, key=lambda c: _h(seed, "all", c))
    extras = sorted(extras, key=lambda c: _h(seed, "all", c))
    doc = {"schema": "r259_pool_v1", "name": "all", "seed": int(seed),
           "size": len(mains) + len(extras), "main_cids": mains,
           "extra_cids": extras, "main_count": len(mains),
           "extra_count": len(extras),
           "sha256": hashlib.sha256(json.dumps(
               [mains, extras]).encode()).hexdigest()}
    prov_doc = {"pool": "all", "sources": {str(c): prov.get(c)
                                           for c in mains + extras}}
    return doc, prov_doc
