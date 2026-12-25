"""R23.1 corrections: semantic_status, route attribution, engine V-levels."""
import hashlib
import time

from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import decks as DK, hand_api as HA

from . import engine_lab_v2 as EV2
from . import paths
from .corrections_md import (_md_engine, _md_fix,
                             _md_routes)
from . import routes as RT
from . import semantic_status as SS


def _trace_summary(trace):
    out = []
    for s in trace or ():
        a = s.get("action") if isinstance(s, dict) and "action" in s else s
        if not isinstance(a, dict):
            continue
        cid = a.get("cid")
        out.append({"type": a.get("type"), "cid": cid,
                    "name": ID.name(cid) if cid else None,
                    "eid": a.get("eid")})
    return out


def fix_acceptance():
    src = paths.R231_OUT / "acceptance_r231_results.json"
    acc = paths.read_json(src)
    if not acc:
        return {"error": "missing %s" % src}
    cache, counts = {}, {"user": {}, "heldout": {}}
    out = dict(acc)
    for key in ("user", "heldout_all", "heldout_non_disputed",
                "heldout_disputed"):
        rows = acc.get(key) or []
        fixed, _ = SS.fix_rows(rows)
        out[key] = fixed
        bucket = "user" if key == "user" else "heldout"
        if key in ("user", "heldout_all"):
            for r in fixed:
                st = r.get("semantic_status") or "none"
                counts[bucket][st] = counts[bucket].get(st, 0) + 1
    out["semantic_status_fix"] = {
        "source": paths.rel(src),
        "nulls_before": {
            "user": sum(1 for r in acc.get("user") or ()
                        if r.get("semantic_status") is None),
            "heldout_all": sum(1 for r in acc.get("heldout_all") or ()
                               if r.get("semantic_status") is None)},
        "nulls_after": {
            "user": sum(1 for r in out["user"]
                        if r.get("semantic_status") is None),
            "heldout_all": sum(1 for r in out["heldout_all"]
                               if r.get("semantic_status") is None)},
        "status_counts": counts,
        "note": "all other row fields preserved verbatim"}
    paths.write_json(paths.OUT / "acceptance_r231_fixed.json", out)
    return {k: out[k] for k in ("semantic_status_fix",)}


def route_attribution():
    deck = DK.load_deck("hero")
    state = {"hand": [32807846, 40044918]}
    rows = []
    for cid in (14558127, 32807846, 40044918):
        old_s = old_e = old_err = None
        try:
            old_s = HA.find_start_routes(cid, "hero", state)
            old_e = HA.find_extension_routes(cid, "hero", state)
        except Exception as exc:
            old_err = repr(exc)
        new = RT.analyze_routes(cid, deck, state, depth=3, budget=120)
        insts = new.get("instances") or []
        rows.append({
            "card": cid, "name": ID.name(cid),
            "old": {
                "start_roles": (old_s or {}).get("roles"),
                "start_trace": _trace_summary(
                    (old_s or {}).get("state_trace")),
                "extension_roles": (old_e or {}).get("roles"),
                "extension_trace": _trace_summary(
                    (old_e or {}).get("state_trace")),
                "error": old_err},
            "new": {
                "start_route_count": sum(i["start_route_count"]
                                         for i in insts),
                "extension_route_count": sum(i["extension_route_count"]
                                             for i in insts),
                "start_first_traces": [
                    _trace_summary([{"action": s} for s in r["trace"]])
                    for i in insts for r in i["start_routes"][:2]],
                "extension_first_traces": [
                    _trace_summary([{"action": s} for s in r["trace"]])
                    for i in insts for r in i["extension_routes"][:2]],
                "alone_effective": insts[0]["alone_effective"] if insts
                else None,
                "baseline_without_card": new.get("baseline_without_card")},
        })
    return rows


def engine_crosswalk():
    ev = paths.read_json(paths.OUT / "engine_validation_r24.json") or EV2.run()
    rows = []
    for p in ev.get("probes") or ():
        old = p.get("r231") or {}
        rows.append({
            "label": p["label"], "card": p["card"], "name": p["name"],
            "old_verified": old.get("old_verified"),
            "old_hits": old.get("old_hits"),
            "old_initial_labels": old.get("old_labels"),
            "new_level": p["levels"]["level"],
            "new_v1": p["levels"]["V1"], "new_v2": p["levels"]["V2"],
            "new_v3": p["levels"]["V3"], "new_v4": p["levels"]["V4"],
            "new_v5": p["levels"]["V5"],
            "v5_hits": p["levels"]["v5_hits"],
            "divergence": p.get("divergence"),
        })
    return rows


def frozen_manifest():
    files = []
    for base in (paths.R231_OUT, paths.ROOT / "experiments/circular_v2/r23_results"):
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            files.append({"path": paths.rel(p), "size": p.stat().st_size,
                          "sha256": h})
    out = {"schema": "r24_frozen_manifest_v1",
           "note": "R23/R23.1 result files hashed read-only; R24 writes only "
                   "to r24_results/",
           "file_count": len(files), "files": files}
    paths.write_json(paths.OUT / "frozen_r231_manifest.json", out)
    return {"file_count": len(files)}


def run():
    t0 = time.perf_counter()
    fix = fix_acceptance()
    rows = route_attribution()
    xrows = engine_crosswalk()
    man = frozen_manifest()
    ev_stats = (paths.read_json(paths.OUT / "engine_validation_r24.json")
                or {}).get("stats") or {}
    data = {"schema": "r24_r231_corrections_v1",
            "acceptance": fix["semantic_status_fix"],
            "routes": rows, "engine_crosswalk": xrows,
            "frozen_manifest": man,
            "elapsed_s": round(time.perf_counter() - t0, 3)}
    paths.write_json(paths.OUT / "r231_corrections.json", data)
    lines = ["# R23.1 修正记录（R24）", "",
             "R23/R23.1 冻结结果原样保留（sha256 清单见 "
             "`frozen_r231_manifest.json`）；本节记录对 R23.1 结论的修正与"
             "复核，不覆盖历史文件。", ""]
    lines += _md_fix(fix)
    lines += _md_routes(rows)
    lines += _md_engine(xrows, ev_stats)
    lines += ["## 4. 保留与修正一览", "",
              "- 保留：R23.1 虚拟卡/上下文角色结论、验收通过率本身"
              "（semantic_status 为空不改变 passed）。",
              "- 修正：semantic_status 现为逐卡实际计算值（见 "
              "`acceptance_r231_fixed.json`）；路由归因不再返回全局 top_trace。",
              "- 修正：引擎验证从关键词匹配升级为 V0–V5 分级，"
              "旧 4 条 unverified 的情景已修复并复核。",
              ""]
    paths.write_text(paths.OUT / "R231_CORRECTIONS.md", "\n".join(lines))
    return data


if __name__ == "__main__":
    d = run()
    print("routes:", [(r["card"], r["old"]["start_roles"],
                       r["new"]["start_route_count"],
                       r["new"]["extension_route_count"]) for r in d["routes"]])
    print(d["acceptance"]["status_counts"])
    print("frozen:", d["frozen_manifest"], "elapsed", d["elapsed_s"])
