"""Write YDK, Chinese decklist, rationale text and run JSON."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import paths as P


def decklist_zh(main_c, extra_c):
    lines = ["主卡组（40张）"]
    for cid, n in sorted(main_c.items()):
        lines.append("%s（%d）× %d" % (C.name(cid), int(cid), int(n)))
    lines.append("额外卡组（%d张）" % sum(extra_c.values()))
    for cid, n in sorted(extra_c.items()):
        lines.append("%s（%d）× %d" % (C.name(cid), int(cid), int(n)))
    return "\n".join(lines)


def rationale_md(ex):
    lines = ["## 主卡组逐卡说明"]
    for r in ex.get("main") or ([]):
        lines.append("- " + r["zh"])
    lines.append("\n## 额外卡组逐卡说明")
    for r in ex.get("extra") or ([]):
        lines.append("- " + r["zh"])
    return "\n".join(lines) + "\n"


def write_outputs(rec, name):
    main_c = Counter({int(k): int(v) for k, v in
                      (rec.get("main_counts") or {}).items()})
    extra_c = Counter({int(k): int(v) for k, v in
                       (rec.get("extra_counts") or {}).items()})
    main_arr = [c for c, n in sorted(main_c.items()) for _ in range(n)]
    extra_arr = [c for c, n in sorted(extra_c.items()) for _ in range(n)]
    P.ensure(P.OUT / "decks")
    P.ensure(P.OUT / "runs")
    P.ensure(P.OUT / "reports")
    ydk_path = P.OUT / "decks" / ("%s.ydk" % name)
    P.write_ydk(ydk_path, {"main": main_arr, "extra": extra_arr, "side": []})
    P.write_text(P.OUT / "reports" / ("decklist_%s.txt" % name),
                 decklist_zh(main_c, extra_c) + "\n")
    if rec.get("explanation"):
        P.write_text(P.OUT / "reports" / ("rationale_%s.md" % name),
                     rationale_md(rec["explanation"]))
    P.write_json(P.OUT / "runs" / ("%s.json" % name), rec)
    return {"ydk": P.rel(ydk_path),
            "run": P.rel(P.OUT / "runs" / ("%s.json" % name)),
            "decklist": P.rel(P.OUT / "reports" /
                              ("decklist_%s.txt" % name)),
            "rationale": P.rel(P.OUT / "reports" /
                               ("rationale_%s.md" % name))}
