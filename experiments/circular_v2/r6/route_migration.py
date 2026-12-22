"""R6 semantic route migration; re-executes every attempt in the real engine."""
import time

from ..native_duel import find_root
from .core import ensure_results, read_json, write_json
from .route_runtime import _incremental, migrate_one
from .route_setup import build_transfer_setup, extract_ops

CATEGORIES = (
    "precondition_unmet", "target_already_in_hand", "deck_missing_object",
    "new_optional_prompt", "index_shift", "protocol_unsupported",
    "semantic_mismatch", "legal_migration_success")


def run_route_migration(root=None, corpus=None, incremental=True):
    from script_model.engine.corpus import Corpus
    root = root or find_root()
    own = corpus is None
    if corpus is None:
        corpus = Corpus(root=root)
    try:
        decks = ("原神.ydk", "耀圣.ydk")
        r5_perf = read_json(root / "experiments" / "circular_v2" /
                            "r5_results" / "perf.json")
        out = {"schema": "r6_route_migration_v1", "decks": {},
               "r5_baseline": {}, "categories": {k: 0 for k in CATEGORIES}}
        for deck_name in decks:
            setup = build_transfer_setup(deck_name, root, corpus)
            cfg = setup["cfg"]
            deck_rows = {"deck": deck_name, "sources": [],
                         "cross_hand": [], "same_hand": []}
            for si, prefix in enumerate(setup["source_prefixes"]):
                ops, meta = extract_ops(setup["source_spec"], prefix, cfg,
                                        root, corpus)
                deck_rows["sources"].append({
                    "source_index": si, "prefix_len": len(prefix),
                    "ops_total": len(ops) if ops else None,
                    "extract": meta,
                    "ops": [{k: o.get(k) for k in ("kind", "pt", "action",
                                                   "codes", "label")}
                            for o in (ops or [])]})
                if not ops:
                    continue
                for kind, targets in (("cross_hand", setup["targets"]),
                                      ("same_hand", setup["same_targets"])):
                    for tname, tspec in targets:
                        t0 = time.perf_counter()
                        rec = migrate_one(tname, tspec, ops, cfg, root, corpus)
                        rec["elapsed_sec"] = round(time.perf_counter() - t0, 4)
                        rec["source_index"] = si
                        rec["target_hand"] = list(tspec.get("hand", ()))
                        if rec["success"] and incremental:
                            inc = _incremental(tspec, rec.pop("entries", []),
                                               cfg, root, corpus)
                            rec["incremental"] = inc
                        else:
                            rec.pop("entries", None)
                        out["categories"][rec["category"]] = (
                            out["categories"].get(rec["category"], 0) + 1)
                        deck_rows[kind].append(rec)
            out["decks"][deck_name] = deck_rows
            perf_key = next(k for k in r5_perf if k.replace(".ydk", "") ==
                            deck_name.replace(".ydk", ""))
            rp = r5_perf[perf_key]
            out["r5_baseline"][deck_name] = {
                "cross_hand": {"attempts": rp["transfer"]["attempts"],
                               "success": rp["transfer"]["replay_ok"]},
                "same_hand": {"attempts":
                              rp["transfer_same_hand"]["attempts"],
                              "success": rp["transfer_same_hand"]["replay_ok"]}}
        for deck_name, dr in out["decks"].items():
            for kind in ("cross_hand", "same_hand"):
                rows = dr[kind]
                dr[kind + "_summary"] = {
                    "attempts": len(rows),
                    "success": sum(1 for r in rows if r["success"]),
                    "categories": {c: sum(1 for r in rows
                                          if r["category"] == c)
                                   for c in CATEGORIES
                                   if any(r["category"] == c for r in rows)}}
        out["summary"] = {
            "categories": out["categories"],
            "new_optional_prompts_handled": sum(
                len(r.get("new_optional_prompts", ()))
                for d in out["decks"].values()
                for k in ("cross_hand", "same_hand") for r in d[k]),
            "index_shifts_handled": sum(
                len(r.get("index_shifts", ()))
                for d in out["decks"].values()
                for k in ("cross_hand", "same_hand") for r in d[k]),
            "cross_hand": {
                "attempts": sum(len(d["cross_hand"])
                                for d in out["decks"].values()),
                "success": sum(1 for d in out["decks"].values()
                               for r in d["cross_hand"] if r["success"])},
            "same_hand": {
                "attempts": sum(len(d["same_hand"])
                                for d in out["decks"].values()),
                "success": sum(1 for d in out["decks"].values()
                               for r in d["same_hand"] if r["success"])}}
        out["summary"]["r5_same_hand_success"] = sum(
            v["same_hand"]["success"] for v in out["r5_baseline"].values())
        out["summary"]["r5_cross_hand_success"] = sum(
            v["cross_hand"]["success"] for v in out["r5_baseline"].values())
        out["written"] = write_json(ensure_results() / "route_migration.json",
                                    out)
        return out
    finally:
        if own:
            corpus.close()


if __name__ == "__main__":
    import json
    r = run_route_migration()
    print(json.dumps({"summary": r["summary"], "categories": r["categories"],
                      "r5": r["r5_baseline"], "written": r["written"]},
                     ensure_ascii=False, indent=1))
