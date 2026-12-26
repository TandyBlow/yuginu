"""Build the full-pool compact semantic cache (multiprocessing)."""
import argparse
import multiprocessing as mp
import time

from . import paths as P, pool as PL, semantics as SM


def _one(cid):
    try:
        return int(cid), [dict(a) for a in SM.build_actions(int(cid))], None
    except Exception as exc:
        return int(cid), [], type(exc).__name__ + ":" + str(exc)


def build(workers=10, force=False, limit=None):
    P.ensure(P.CACHE)
    cids = PL.full_cids()
    if limit:
        cids = cids[:int(limit)]
    old = {}
    if not force and PL.SEM_CACHE.exists():
        old = {k: v for k, v in (P.read_json(PL.SEM_CACHE).get("cards") or {}).items()}
    missing = [c for c in cids if str(c) not in old]
    t0 = time.perf_counter()
    errors = {}
    rows = []
    if missing:
        with mp.Pool(int(workers)) as pool:
            rows = pool.map(_one, missing, chunksize=4)
        for cid, acts, err in rows:
            if err:
                errors[str(cid)] = err
            old[str(cid)] = acts
    elapsed = round(time.perf_counter() - t0, 2)
    doc = {"schema": "r2510_sem_full_v1", "n_cids": len(cids),
           "n_extracted": len(missing), "elapsed_s": elapsed,
           "workers": int(workers), "errors": errors, "cards": {str(c): old.get(str(c), [])
                                                               for c in cids}}
    P.write_json(PL.SEM_CACHE, doc)
    return {"n_cids": len(cids), "n_extracted": len(missing),
            "elapsed_s": elapsed, "errors": len(errors)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="build R25.10 full semantic cache")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    res = build(workers=args.workers, force=args.force, limit=args.limit)
    print(res, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
