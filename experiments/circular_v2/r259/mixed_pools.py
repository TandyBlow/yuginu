"""Stratified mixed pools 50/100/200/500/1000 and frozen held-out pool."""
import hashlib
import json

from experiments.circular_v2.r251 import cards as C

from . import paths as P
from .mixed_const import (GENERIC_ST, HANDTRAPS, HELDOUT_DECKS, SIZES)  # noqa
from .mixed_master import (_db_candidates, _deck_paths, _h, master)  # noqa
from .mixed_pools_build import (_classify, build_all_pool,  # noqa
                                build_heldout, build_pool)
from .mixed_pools_build import _deck_paths  # noqa


def write_pool(doc, prov_doc):
    P.ensure(P.POOLS)
    P.write_json(P.POOLS / ("%s.json" % doc["name"]), doc)
    P.write_json(P.POOLS / ("provenance_%s.json" % doc["name"]), prov_doc)
    return doc


def load_pool(name):
    return P.read_json(P.POOLS / ("%s.json" % name))


def ensure_all(sizes=SIZES, seed=259, force=False):
    md = master()
    out = []
    for n in sizes:
        name = "mixed_%d" % int(n)
        if not force and (P.POOLS / ("%s.json" % name)).exists():
            doc = load_pool(name)
        else:
            doc, prov = build_pool(n, seed=seed, master_doc=md)
            write_pool(doc, prov)
        out.append(doc)
    name = "heldout"
    if force or not (P.POOLS / ("%s.json" % name)).exists():
        doc, prov = build_heldout(seed=seed)
        write_pool(doc, prov)
    out.append(load_pool(name))
    if force or not (P.POOLS / "all.json").exists():
        doc, prov = build_all_pool(seed=seed)
        write_pool(doc, prov)
    return out


def isolation_check(name):
    doc = load_pool(name)
    allowed = {"schema", "name", "seed", "size", "main_cids", "extra_cids",
               "main_count", "extra_count", "sha256"}
    extra_keys = sorted(set(doc) - allowed)
    main_extra_overlap = sorted(set(doc["main_cids"]) &
                                set(doc["extra_cids"]))
    extra_in_main = [c for c in doc["main_cids"] if C.is_extra(c)]
    main_in_extra = [c for c in doc["extra_cids"] if not C.is_extra(c)]
    sha_ok = doc["sha256"] == hashlib.sha256(json.dumps(
        [doc["main_cids"], doc["extra_cids"]]).encode()).hexdigest()
    return {"pool": name, "size": doc["size"],
            "main": len(doc["main_cids"]), "extra": len(doc["extra_cids"]),
            "extra_keys": extra_keys, "overlap": main_extra_overlap,
            "extra_in_main": extra_in_main,
            "main_in_extra": main_in_extra, "sha_ok": sha_ok,
            "ok": not (extra_keys or main_extra_overlap or extra_in_main or
                       main_in_extra) and sha_ok}
