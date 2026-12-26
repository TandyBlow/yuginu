"""P0: real-engine verification of non-dominated demand routes."""
import concurrent.futures as CF
import json
import time

from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import p0_solve as PS
from experiments.circular_v2.r2512 import runtime as RT


def verify_doc(doc, force=False):
    vkey, hkey, mode = doc["vector"], doc["hand_key"], doc["mode"]
    path = PS.cache_file(vkey, hkey, mode)
    if path.exists() and doc.get("engine") and not force:
        return doc
    vector = K.vec_from_key(vkey)
    hvec = K.vec_from_key(hkey)
    fill = RT.fillers("A")
    deck = RT.vector_deck(vector, fill=fill, extra_variant="loose")
    hand = RT.make_hand(hvec, fill)
    eng = dict(doc.get("engine") or {})
    t0 = time.time()
    for rid, route in (doc.get("routes") or {}).items():
        if rid in eng and not force:
            continue
        res = EH.verify_route(deck, hand, route)
        ch = res.get("chosen") or {}
        eng[rid] = {
            "ok": bool(res.get("ok")),
            "executed": ch.get("executed"),
            "checks_all": ch.get("checks_all"),
            "zones_match_model": ch.get("zones_match_model"),
            "error": ch.get("error"),
            "mismatch": ch.get("mismatch"),
            "route_caps": route.get("caps") or [],
            "attempts": [{"option_mode": a.get("option_mode"),
                          "executed": a.get("executed"),
                          "checks_all": a.get("checks_all"),
                          "zones_match_model": a.get("zones_match_model"),
                          "mismatch": a.get("mismatch"),
                          "error": a.get("error")}
                         for a in (res.get("attempts") or ())],
        }
    doc["engine"] = eng
    doc["verify_seconds"] = round(time.time() - t0, 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"),
                  default=str)
    import os
    os.replace(tmp, path)
    return doc


def verify_task(args):
    vkey, hkey, mode, force = args
    path = PS.cache_file(vkey, hkey, mode)
    if not path.exists():
        return {"vkey": vkey, "hkey": hkey, "missing": True}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("engine") and not force:
        return {"vkey": vkey, "hkey": hkey, "skipped": True,
                "n_ok": sum(1 for v in doc["engine"].values()
                            if v.get("ok")),
                "n_routes": len(doc["engine"])}
    doc = verify_doc(doc, force=force)
    eng = doc.get("engine") or {}
    return {"vkey": vkey, "hkey": hkey, "skipped": False,
            "n_routes": len(eng),
            "n_ok": sum(1 for v in eng.values() if v.get("ok")),
            "seconds": doc.get("verify_seconds")}


def verify_all(mode="strict", workers=6, force=False, only=""):
    tasks = []
    for t in PS.all_tasks(mode=mode):
        vkey, hkey = t[0], t[1]
        if only and (vkey + ":" + hkey) not in set(only.split(";")):
            continue
        tasks.append((vkey, hkey, mode, force))
    out = []
    if workers <= 1:
        for t in tasks:
            out.append(verify_task(t))
            print("V", out[-1], flush=True)
    else:
        with CF.ProcessPoolExecutor(max_workers=workers) as ex:
            for i, r in enumerate(ex.map(verify_task, tasks)):
                out.append(r)
                print("V %d/%d %s" % (i + 1, len(tasks), r), flush=True)
    summary = {
        "mode": mode, "n_hands": len(tasks),
        "n_routes": sum(r.get("n_routes", 0) for r in out),
        "n_ok": sum(r.get("n_ok", 0) for r in out),
        "missing": sum(1 for r in out if r.get("missing")),
        "results": out,
    }
    return summary
