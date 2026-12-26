"""P13: freeze source/config/pool/results and compare with R25.9 history."""
import glob
import json
import os
import platform
import sqlite3

from experiments.circular_v2.r251 import cards as C

from . import paths as P, search as S


def _files():
    out = {}
    for f in sorted(glob.glob(str(P.R2510 / "*.py"))):
        out[os.path.basename(f)] = {"sha256": P.sha_file(f),
                                    "bytes": os.path.getsize(f)}
    return out


def _db_info():
    info = {}
    for key, path in (("cards_cdb", P.CARD_DB), ("v2_index", P.V2_INDEX),
                      ("sem_cache", P.CACHE / "sem_full.json")):
        if os.path.exists(path):
            info[key] = {"path": str(path), "bytes": os.path.getsize(path),
                         "sha256": P.sha_file(path)}
    return info


def _d5_deck():
    p = P.R259_OUT / "experiments" / "exp_decks.json"
    if not p.exists():
        return None
    d = json.load(open(p, encoding="utf-8"))
    d5 = (d.get("decks") or {}).get("D5")
    if not d5:
        return None
    main = [int(x) for x in d5.get("main") or []]
    extra = [int(x) for x in d5.get("extra") or []]
    from collections import Counter
    return {"name": d5.get("name"), "variant": d5.get("variant"),
            "pool": d5.get("pool"), "target": d5.get("target"),
            "main": main, "extra": extra,
            "main_counts": {str(k): v for k, v in Counter(main).items()},
            "extra_counts": {str(k): v for k, v in Counter(extra).items()},
            "metrics": d5.get("metrics"),
            "hand_classes": d5.get("hand_classes"),
            "core_tactics": d5.get("core_tactics")}


def _route_components(r):
    out = {int(r["target"])}
    out |= {int(x) for x in (r.get("deck_req") or {})}
    out |= {int(x) for x in (r.get("extra_req") or {})}
    return out


def build_manifest(target, verified_routes, extra=None):
    manifest = {
        "round": "R25.10", "target": int(target),
        "python": platform.python_version(), "platform": platform.platform(),
        "seed": 7, "search_opts": S.DEFAULT_OPTS,
        "source_files": _files(), "databases": _db_info(),
        "verified_routes": [
            {"route_id": r["route_id"], "route_class": r["route_class"],
             "yield_tier": r["yield"]["tier"],
             "components": sorted(_route_components(r)),
             "final_zones": r["final_zones"]}
            for r in verified_routes],
        "source_hash": P.sha_obj(_files()),
        "discovery_hash": P.sha_obj([
            (r["route_id"], r["final_zones"]) for r in verified_routes]),
        "engine_verification_hash": P.sha_obj([
            (r["route_id"], (r.get("engine_verify") or {}).get("ok"),
             [v.get("ok") for v in
              ((r.get("engine_verify") or {}).get("variants") or [])])
            for r in verified_routes]),
    }
    if extra:
        manifest.update(extra)
    manifest["freeze_hash"] = P.sha_obj({
        "source": manifest["source_hash"],
        "discovery": manifest["discovery_hash"],
        "engine": manifest["engine_verification_hash"],
        "databases": manifest["databases"]})
    return manifest


def compare_with_r259(target, verified_routes):
    d5 = _d5_deck()
    d5_main = set(d5["main_counts"]) if d5 else set()
    d5_all = d5_main | set(d5["extra_counts"] if d5 else {})
    tgt_sc = set(C.setcodes(int(target)))
    lines = []
    for r in verified_routes:
        comp = _route_components(r)
        theme = sorted(c for c in comp if c != int(target) and
                       set(C.setcodes(c)) & tgt_sc)
        cross = sorted(c for c in comp if c != int(target) and
                       not (set(C.setcodes(c)) & tgt_sc))
        not_in_d5 = sorted(c for c in comp if str(c) not in d5_all)
        tags = []
        if len(theme) >= 3:
            tags.append("rediscovered_common_line")
        if cross:
            tags.append("different_line_cross_theme")
        if not_in_d5:
            tags.append("not_in_r259_results")
        tags.append("community_status_unverified")
        lines.append({
            "route_id": r["route_id"],
            "theme_components": [{"cid": c, "name": C.name(c)}
                                 for c in theme],
            "cross_components": [{"cid": c, "name": C.name(c)}
                                 for c in cross],
            "not_in_r259_d5": [{"cid": c, "name": C.name(c)}
                               for c in not_in_d5],
            "classification": tags,
        })
    return {
        "d5_deck": d5,
        "r259_d5_summary": {
            "n_main": len(d5["main"]) if d5 else None,
            "n_extra": len(d5["extra"]) if d5 else None,
            "has_target": str(int(target)) in d5_main if d5 else None,
            "has_extra_deck": bool(d5["extra"]) if d5 else None,
        },
        "lines": lines,
        "notes": ["R25.9 D5 为历史冻结结果，未修改其文件",
                  "rediscovered_common_line 依据刻魔 setcode 核心组件>=3 判定",
                  "社区未知无法用本地数据证明，标记为 community_status_unverified"]}
