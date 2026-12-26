"""R25.8-local semantic flag cache (never writes frozen r256_results)."""
from experiments.circular_v2.r256 import eval_sem as ESEM
from experiments.circular_v2.r258 import paths as P

_PATH = P.OUT / "cache" / "sem_r258_pool.json"


def build_sem(cids, name="r258_pool"):
    cids = [int(c) for c in cids]
    path = P.OUT / "cache" / ("sem_%s.json" % name)
    cache = P.read_json(path) if path.exists() else {}
    out, changed = {}, False
    for c in cids:
        k = str(c)
        if k in cache:
            out[c] = cache[k]
        else:
            out[c] = ESEM.card_sem(c)
            changed = True
    if changed:
        P.write_json(path, {str(k): v for k, v in out.items()})
    return out
