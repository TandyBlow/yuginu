"""Build the R19 tactic database from real verified routes."""
import argparse
import json
import time
from collections import Counter

from ..r18 import testset as T
from ..r17.backend import shared_corpus_instance
from . import paths
from . import tactic_extract as TE
from . import validate_r18_core as C


def _sig(t):
    cl = (t.get("clauses") or [{}])[0]
    return json.dumps({
        "hand_min": sorted((int(k), int(v)) for k, v in
                           (cl.get("hand_min") or {}).items()),
        "roles": [(g.get("need"), g.get("any"),
                   sorted(g.get("eligible") or []))
                  for g in (cl.get("hand_roles") or [])],
        "deck_min": sorted((int(k), int(v)) for k, v in
                           (cl.get("deck_min") or {}).items()),
        "extra_min": sorted((int(k), int(v)) for k, v in
                            (cl.get("extra_min") or {}).items()),
    }, sort_keys=True)


def build_from_r18(only=None, corpus=None):
    corpus = corpus or shared_corpus_instance()
    cases = {c["case_id"]: c for c in C.load_cases()}
    answers = T.load_answers()["answers"]
    out = []
    for cid, case in sorted(cases.items()):
        if only and cid not in only:
            continue
        ans = answers.get(cid) or {}
        route = ans.get("route")
        if not route:
            continue
        spec, meta, _prefix = C.prepare(case, corpus)
        tac = TE.extract_tactic(
            spec, route, viewer=1, corpus=corpus,
            source_meta={"case_id": cid, "split": case["split"],
                         "group": case["group"], "deck": case["self_deck"],
                         "source": "r18_answer_route"})
        if not tac.get("ok"):
            out.append({"case_id": cid, "ok": False,
                        "error": tac.get("error")})
            continue
        tac["case_id"] = cid
        tac["split"] = case["split"]
        tac["deck_group"] = case["group"]
        tac["self_deck"] = case["self_deck"]
        tac["opp_deck"] = case["opp_deck"]
        tac["opening_hand"] = list(meta["expected_self_opening"]) + [
            meta["expected_next_draw_self"]]
        tac["constraint_signature"] = _sig(tac)
        out.append(tac)
    # cluster by signature
    by_sig = {}
    for t in out:
        if t.get("ok"):
            by_sig.setdefault(t["constraint_signature"], []).append(
                t["tactic_id"])
    for t in out:
        if t.get("ok"):
            members = by_sig.get(t["constraint_signature"], [])
            t["cluster_id"] = "C_" + str(abs(hash(t["constraint_signature"]))
                                         % 100000000)
            t["cluster_size"] = len(members)
    return out


def summarize(tactics):
    ok = [t for t in tactics if t.get("ok")]
    rows = []
    for t in ok:
        cl = (t.get("clauses") or [{}])[0]
        rows.append({
            "tactic_id": t["tactic_id"], "case_id": t.get("case_id"),
            "split": t.get("split"), "group": t.get("deck_group"),
            "cluster_id": t.get("cluster_id"),
            "cluster_size": t.get("cluster_size"),
            "hand_min": " ".join(f"{k}x{v}" for k, v in
                                 sorted(t["hand_min"].items())),
            "roles_n": len(t.get("hand_roles") or []),
            "deck_min_n": len(t.get("deck_min") or {}),
            "extra_min_n": len(t.get("extra_min") or {}),
            "random_required": t.get("random_required"),
            "normal_summons": t["resources"]["normal_summon_count"],
            "hopt_n": len(t["resources"]["hopt_effects"]),
            "search_targets_n": len(t["resources"]["search_targets"]),
            "used_initial_n": len(t["resources"]["used_initial_hand"]),
            "unused_initial_n": len(t["resources"]["unused_initial_hand"]),
            "generic_cost_n": len(t["resources"]["generic_costs"]),
            "route_len": t["plan"]["route_len"],
            "extract_sec": t["extract_sec"],
            "source": t["source_meta"].get("source"),
        })
    return rows


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--only", nargs="+", default=None)
    p.add_argument("--tag", default="")
    a = p.parse_args(argv)
    t0 = time.perf_counter()
    tactics = build_from_r18(only=a.only)
    rows = summarize(tactics)
    out = {"n": len(tactics), "ok": sum(1 for t in tactics if t.get("ok")),
           "tactics": tactics, "elapsed_sec": round(time.perf_counter() - t0, 2)}
    name = "tactics_db" + (f"_{a.tag}" if a.tag else "")
    paths.write_json(paths.OUT / (name + ".json"), out)
    paths.write_csv(paths.OUT / (name + ".csv"), rows)
    print(json.dumps({
        "n": out["n"], "ok": out["ok"],
        "clusters": len(set(t.get("cluster_id") for t in tactics
                            if t.get("ok"))),
        "hand_min_sizes": dict(Counter(len(t.get("hand_min") or {}) for t in
                                       tactics if t.get("ok"))),
        "random": sum(1 for t in tactics if t.get("random_required")),
        "elapsed_sec": out["elapsed_sec"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
