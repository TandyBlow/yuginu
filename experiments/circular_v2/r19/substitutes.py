"""Functional-equivalent / substitute component discovery and validation."""
import argparse
import copy
import json
import sqlite3
import time
from collections import Counter, defaultdict

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18 import testset as T
from ..r18 import v2_features as VF
from ..r18.search_runner import run_search
from . import fairness as F
from . import paths
from . import tactic_db
from . import validate_r18_core as C


def _conn():
    return sqlite3.connect(f"file:{VF.INDEX}?mode=ro", uri=True)


def _setcode(code):
    con = _conn()
    r = con.execute(
        "select json_extract(json,'$.meta.setcode') from card where card_id=?",
        (int(code),)).fetchone()
    return int(r[0] or 0) if r else 0


def feature_sig(code):
    f = VF.features(code)
    m = VF.meta(code)
    provs = frozenset(f.get("provisions") or ())
    reqs = frozenset(f.get("requirements") or ())
    keys = tuple(sorted(k for k in (
        "special_summon", "self_ss", "search", "draw", "negate",
        "chain_negate", "destroy", "revive", "place_field", "level_change",
        "attr_change", "ss_restrict", "attack_restrict", "activate_restrict",
        "from_hand", "from_grave", "from_deck", "from_extra", "be_material")
        if f.get(k)))
    return {
        "code": int(code), "kind": m.get("kind"), "type": m.get("type"),
        "race": m.get("race"), "attribute": m.get("attribute"),
        "level": m.get("level"), "atk": m.get("atk_eff"),
        "def": m.get("def"), "link": m.get("link"), "extra": m.get("extra"),
        "setcode": _setcode(code),
        "provisions": sorted(provs), "requirements": sorted(reqs),
        "flags": keys,
    }


def similarity(a, b):
    sa = feature_sig(a)
    sb = feature_sig(b)
    score = 0.0
    pa, pb = set(sa["provisions"]), set(sb["provisions"])
    ra, rb = set(sa["requirements"]), set(sb["requirements"])
    if pa or pb:
        score += 2.0 * len(pa & pb) / max(1, len(pa | pb))
    if ra or rb:
        score += 1.0 * len(ra & rb) / max(1, len(ra | rb))
    fa, fb = set(sa["flags"]), set(sb["flags"])
    if fa or fb:
        score += 2.0 * len(fa & fb) / max(1, len(fa | fb))
    if sa["kind"] == sb["kind"]:
        score += 0.5
    if sa["kind"] == "monster":
        score += 0.5 * (sa["attribute"] == sb["attribute"])
        score += 0.5 * (sa["race"] == sb["race"])
        score += 0.5 * (sa["level"] == sb["level"])
        score += 0.25 * (sa["extra"] == sb["extra"])
    if sa["setcode"] and sa["setcode"] == sb["setcode"]:
        score += 2.0
    return round(score, 4)


def functional_clusters(codes, threshold=3.0):
    codes = sorted(set(int(c) for c in codes))
    parent = {c: c for c in codes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i, a in enumerate(codes):
        for b in codes[i + 1:]:
            if similarity(a, b) >= threshold:
                union(a, b)
    groups = defaultdict(list)
    for c in codes:
        groups[find(c)].append(c)
    return [
        {"cluster_id": f"FC_{idx}", "codes": sorted(g),
         "names": [decks.card_name(c) for c in sorted(g)],
         "size": len(g)}
        for idx, g in enumerate(sorted(groups.values(),
                                       key=lambda x: (-len(x), x)))
        if len(g) > 1
    ]


def deck_codes(deck_path):
    d = decks.parse_ydk(str(deck_path))
    return list(d["main"]), list(d["extra"])


def v2_expand_pool(base_codes, max_size=None, include_generic=False):
    """Cards sharing setcode or functional flags with base deck, V2-indexed."""
    base = sorted(set(int(c) for c in base_codes))
    setcodes = set()
    for c in base:
        sc = _setcode(c)
        if sc:
            setcodes.add(sc)
    con = _conn()
    pool = set(base)
    if setcodes:
        q = ",".join("?" for _ in setcodes)
        rows = con.execute(
            f"select distinct card_id from card where "
            f"json_extract(json,'$.meta.setcode') in ({q})",
            tuple(sorted(setcodes))).fetchall()
        pool |= {int(r[0]) for r in rows}
    if include_generic:
        base_flags = set()
        for c in base:
            base_flags |= set(feature_sig(c)["flags"])
        need = [f for f in ("search", "draw", "chain_negate", "self_ss",
                            "revive", "special_summon") if f in base_flags]
        # keep V2-indexed cards sharing at least two role flags
        rows = con.execute("select distinct card_id from card").fetchall()
        for (cid,) in rows:
            cid = int(cid)
            if cid in pool:
                continue
            f = feature_sig(cid)
            if len(set(f["flags"]) & set(need)) >= 2:
                pool.add(cid)
    # main-deck legal candidates only (non-extra), sorted deterministically
    out = []
    for c in sorted(pool):
        m = VF.meta(c)
        if m.get("extra"):
            continue
        if decks.card_data(c) is None:
            continue
        out.append(c)
        if max_size and len(out) >= max_size:
            break
    return out


def _route_for(case_id):
    return T.load_answers()["answers"][case_id]["route"]


def validate_substitute(spec, route, pos, candidate, viewer=1,
                        local_budget=120, local_time=3.0):
    spec2 = copy.deepcopy(spec)
    old = int(spec2["deck"][pos])
    spec2["deck"][pos] = int(candidate)
    corp = shared_corpus_instance()
    sem = F.semantic_replay(spec2, route, viewer, corpus=corp,
                            flexible_hand=False)
    local = None
    if not sem.get("ok") and sem.get("diverged_at") is not None:
        rec = run_search(spec2, prefix=_prefix_to(spec2, route, sem,
                                                   viewer, corp),
                         player=viewer, algo="H1", budget=local_budget,
                         time_limit=local_time, information_mode="public_info",
                         verify=True, corpus=corp)
        win = rec.get("independent_replay") or {}
        local = {"status": rec.get("status"),
                 "win": bool(rec.get("found") and win.get("ok") and
                             (win.get("win") or {}).get("status") == "WIN_SELF"),
                 "route_len": len(rec.get("route") or [])}
    return {"old": old, "candidate": int(candidate), "position": pos,
            "semantic_ok": bool(sem.get("ok")),
            "semantic_diverged_at": sem.get("diverged_at"),
            "semantic_reason": sem.get("reason"),
            "local_replan": local}


def _prefix_to(spec2, route, sem, viewer, corp):
    rr = F.semantic_replay(spec2, route, viewer, corpus=corp,
                           flexible_hand=False, return_prefix=True)
    return rr.get("prefix") or []


def relation_class(rec, sim):
    if rec["candidate"] == rec["old"]:
        return "same_code"
    if rec["semantic_ok"]:
        return "equivalent_in_route"
    if rec.get("local_replan") and rec["local_replan"].get("win"):
        return "substitute_after_local_replan"
    if rec.get("local_replan") and rec["local_replan"].get("status") == \
            "BUDGET_EXHAUSTED":
        return "unknown_budget_exhausted"
    if sim >= 4.0:
        return "role_similar_replay_failed"
    return "unrelated"


def discover_for_case(case_id, top_k=2, local_budget=120, local_time=3.0):
    cases = {c["case_id"]: c for c in C.load_cases()}
    case = cases[case_id]
    spec, meta, _prefix = C.prepare(case, shared_corpus_instance())
    route = _route_for(case_id)
    db = tactic_db.build_from_r18(only=[case_id])
    tac = db[0] if db else None
    if not tac or not tac.get("ok"):
        return {"case_id": case_id, "error": "no_tactic"}
    base_main, base_extra = deck_codes(case["self_deck"])
    # pool from setcode expansion + full deck codes
    pool = v2_expand_pool(base_main, include_generic=False)
    # candidate cards must not break same-name cap 3
    counts = Counter(base_main)
    out = []
    for code, need in sorted(tac["hand_min"].items()):
        pos = [i for i in range(6) if int(spec["deck"][i]) == int(code)]
        if not pos:
            continue
        ranked = sorted(
            (c for c in pool if c != code and counts.get(c, 0) < 3),
            key=lambda c: (-similarity(code, c), c))[:top_k]
        for cand in ranked:
            sim = similarity(code, cand)
            rec = validate_substitute(spec, route, pos[0], cand,
                                      local_budget=local_budget,
                                      local_time=local_time)
            rec["required_code"] = code
            rec["required_name"] = decks.card_name(code)
            rec["candidate_name"] = decks.card_name(cand)
            rec["similarity"] = sim
            rec["relation"] = relation_class(rec, sim)
            out.append(rec)
    return {"case_id": case_id, "tactic_id": tac["tactic_id"],
            "required_codes": sorted(tac["hand_min"]),
            "pool_size": len(pool), "records": out}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--cases", nargs="+", default=[
        "D1_A_zhanji_vs_yaosheng_seed7",
        "D2_B_yaosheng_vs_zhanji_seed7"])
    p.add_argument("--top-k", type=int, default=2)
    p.add_argument("--local-budget", type=int, default=120)
    p.add_argument("--local-time", type=float, default=3.0)
    a = p.parse_args(argv)
    t0 = time.perf_counter()
    results = [discover_for_case(cid, a.top_k, a.local_budget,
                                 a.local_time)
               for cid in a.cases]
    all_codes = set()
    for cid in a.cases:
        case = next(c for c in C.load_cases() if c["case_id"] == cid)
        m, _e = deck_codes(case["self_deck"])
        all_codes |= set(m)
        all_codes |= set(v2_expand_pool(m, max_size=80))
    clusters = functional_clusters(all_codes)
    out = {"cases": results, "clusters": clusters,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "substitutes.json", out)
    print(json.dumps({
        "cases": [{"case_id": r["case_id"], "pool": r.get("pool_size"),
                   "records": [(x["required_code"], x["candidate"],
                                x["relation"], x["similarity"])
                               for x in r.get("records", [])]}
                  for r in results],
        "clusters": len(clusters), "elapsed_sec": out["elapsed_sec"]},
        ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
