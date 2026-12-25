"""Engine verification and deck/count export helpers for CLI."""
from collections import Counter
from pathlib import Path

from . import discover as DI
from . import expand_index as EI
from . import paths as P
from . import sweep as SW


def verify(db, deck, goal):
    cnt = Counter(int(c) for c in deck["main"])
    ex = Counter(int(c) for c in deck["extra"])
    classes, _ = EI.compress_classes(db, sorted(cnt))
    reps = [cs[0] for cs in classes]
    counts = [sum(cnt[c] for c in cs) for cs in classes]
    sw = SW.Sweep(db["tactics"], reps, extra_c=ex)
    ev = sw.evaluate(counts, per_tactic=True)
    active = set(ev["active_tactics"])
    fills = list(deck["fillers"].elements())
    results = []
    for t in db["tactics"]:
        if t["id"] not in active:
            continue
        vr = DI.verify_tactic(t, deck, goal, fills)
        results.append({"tactic_id": t["id"], "ok": bool(vr.get("ok")),
                        "stage": vr.get("stage"),
                        "mismatch": vr.get("mismatch"),
                        "hand": vr.get("hand")})
    return {"n_active": len(active),
            "n_verified": sum(1 for r in results if r["ok"]),
            "results": results}


def write_ydk(path, deck):
    lines = ["#created by yuginu r25.3 optimize", "#main"]
    lines += [str(int(c)) for c in deck["main"]]
    lines += ["#extra"] + [str(int(c)) for c in deck["extra"]]
    lines += ["!side"]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_counts(path, deck, cand, sup):
    rows = []
    for cid, n in sorted(cand.items()):
        if n:
            rows.append(f"{P.name(cid)}({cid}) x{n}")
    for cid, n in sorted(sup.items()):
        if n:
            rows.append(f"{P.name(cid)}({cid}) x{n}")
    for cid, n in sorted(deck["fillers"].items()):
        rows.append(f"{P.name(cid)}({cid}) x{n} [filler]")
    Path(path).write_text("\n".join(rows) + "\n", encoding="utf-8")
