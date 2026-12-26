"""R25.8 candidate pool: R25.6 small pool plus validation handtrap samples."""
import hashlib
import json

from experiments.circular_v2.r258 import cardinfo as CI, paths as P
from experiments.circular_v2.r258.ht_validate import SAMPLES

EXTRA_MAIN = (37617348, 42141493)  # Rescue-ACE target, Mulcharmy Fuwalos


def build_pool(force=False):
    path = P.OUT / "pools" / "r258_pool.json"
    if path.exists() and not force:
        return P.read_json(path)
    base = P.read_json(P.R256_OUT / "pools" / "small.json")
    main = [int(c) for c in base.get("main_cids") or ()]
    extra = [int(c) for c in base.get("extra_cids") or ()]
    added = []
    for s in SAMPLES:
        if s.get("negative"):
            continue
        cid = int(s["cid"])
        if not CI.is_extra(cid) and cid not in main:
            main.append(cid)
            added.append(cid)
    for cid in EXTRA_MAIN:
        if not CI.is_extra(cid) and cid not in main:
            main.append(cid)
            added.append(cid)
    doc = {
        "schema": "r258_pool_v1", "name": "r258_pool",
        "source": "r256_results/pools/small.json + handtrap validation "
                  "samples + Rescue-ACE target + Mulcharmy Fuwalos",
        "main_cids": sorted(main), "extra_cids": sorted(extra),
        "main_count": len(main), "extra_count": len(extra),
        "added_main_cids": sorted(added),
        "r256_small_main_count": len(base.get("main_cids") or ()),
        "sha256_main": hashlib.sha256(
            json.dumps(sorted(main)).encode()).hexdigest(),
        "sha256_extra": hashlib.sha256(
            json.dumps(sorted(extra)).encode()).hexdigest(),
    }
    P.write_json(path, doc)
    return doc
