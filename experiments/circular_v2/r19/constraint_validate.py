"""Validate extracted tactic constraints against real-engine counterfactuals."""
import argparse
import copy
import json
import re
import time
from collections import Counter

from ..r16 import decks
from . import coverage_match as CM
from . import paths
from . import tactic_db
from . import validate_r18_core as C

_CODE_RE = re.compile(r"c(\d+)")
_GEN_CACHE = {}


def _deck_counts(path):
    d = decks.parse_ydk(str(path))
    return Counter(int(x) for x in d["main"]), Counter(int(x) for x in d["extra"])


def _predict(tac, hand, deck_counts, extra_counts):
    cl = (tac.get("clauses") or [tac])[0]
    return CM.hand_clause_ok(cl, Counter(hand), deck_counts, extra_counts)


def _classify(pred, engine_ok, record, tactic):
    if pred and engine_ok:
        return "TP"
    if not pred and engine_ok:
        return "FN"
    if not pred and not engine_ok:
        return "TN"
    reason = record.get("reason") or ""
    if record.get("full_win") is True:
        return "FP_route_failure"
    if record.get("status") == "BUDGET_EXHAUSTED" or \
            record.get("full_budget_exhausted"):
        return "UNKNOWN"
    if "no match for" in reason and re.search(r"c\d+@p\d+:2:", reason):
        return "FP_missing_hand_card"
    return "FP_route_or_other"


def _removal_inputs(tac):
    out = []
    opening = list(tac.get("opening_hand") or [])
    for code_s, tr in (tac.get("hand_requirement_experiment") or {}).get(
            "trials", {}).items():
        code = int(code_s)
        filler = tr.get("filler")
        for trial in tr.get("removal_trials") or []:
            k = int(trial["removed"])
            hand = list(opening)
            for _ in range(k):
                if code in hand:
                    hand.remove(code)
                if filler is not None:
                    hand.append(int(filler))
            out.append({
                "source": "hand_removal_trial", "removed": {str(code): k},
                "filler": filler, "hand": hand, "engine_ok": bool(trial["ok"]),
                "reason": trial.get("reason"),
                "diverged_at": trial.get("diverged_at"),
                "status": None, "full_win": None})
    return out


def _subset_inputs(tac, subset_doc):
    case = subset_doc["case_id"]
    recs = subset_doc["records"]
    spec_case = next((c for c in C.load_cases() if c["case_id"] == case), None)
    if spec_case is None:
        return []
    opening = list(tac.get("opening_hand") or [])
    out = []
    for r in recs:
        hand = list(opening)
        removed = {}
        for pos_s, f in (r.get("fillers") or {}).items():
            pos = int(pos_s)
            removed[str(f["removed"])] = removed.get(str(f["removed"]), 0) + 1
            if 0 <= pos < len(hand):
                hand[pos] = int(f["filler"])
        out.append({
            "source": "subset_experiment", "mask": r["mask"],
            "removed": removed, "hand": hand,
            "engine_ok": bool(r["semantic"]["ok"]),
            "reason": r["semantic"].get("reason"),
            "diverged_at": r["semantic"].get("diverged_at"),
            "status": r["full"].get("status"),
            "full_win": bool(r["full"].get("win")),
            "full_budget_exhausted": bool(
                r["full"].get("status") == "BUDGET_EXHAUSTED")})
    return out


def _generated_truth(tac, n_pos=2, n_neg=2, seed=17):
    """Engine outcomes for swapped opening hands (cached across rounds)."""
    tid = tac.get("tactic_id")
    if tid in _GEN_CACHE:
        return _GEN_CACHE[tid]
    out = []
    _GEN_CACHE[tid] = out
    if tac.get("random_required"):
        return out
    case_id = tac.get("case_id")
    if not case_id:
        return out
    route = (tac.get("plan") or {}).get("route") or []
    if not route:
        return out
    from . import fairness as F
    from ..r17.backend import shared_corpus_instance
    cases = {c["case_id"]: c for c in C.load_cases()}
    case = cases.get(case_id)
    if case is None:
        return out
    corpus = shared_corpus_instance()
    spec, _meta, _prefix = C.prepare(case, corpus)
    opening = list(spec["deck"][:6])
    hm = dict((tac.get("clauses") or [tac])[0].get("hand_min") or
              tac.get("hand_min") or {})
    need = Counter(int(c) for c, n in hm.items() for _ in range(int(n)))
    req_pos, extra_pos = [], []
    for i, code in enumerate(opening):
        if need.get(int(code), 0) > 0:
            need[int(code)] -= 1
            req_pos.append(i)
        else:
            extra_pos.append(i)
    for kind, positions, count in (("pos", extra_pos, n_pos),
                                   ("neg", req_pos, n_neg)):
        for k, pos in enumerate(positions[:count]):
            j = 6 + ((seed * 13 + k * 7 + pos * 3) % (len(spec["deck"]) - 6))
            s2 = copy.deepcopy(spec)
            s2["deck"][pos], s2["deck"][j] = s2["deck"][j], s2["deck"][pos]
            hand = list(s2["deck"][:6])
            rr = F.semantic_replay(s2, route, viewer=1, corpus=corpus,
                                   flexible_hand=True)
            out.append({
                "source": f"generated_swap_{kind}", "hand": hand,
                "engine_ok": bool(rr.get("ok")),
                "reason": rr.get("reason"),
                "diverged_at": rr.get("diverged_at"),
                "status": None, "full_win": None})
    return out


def _generated_inputs(tac, n_pos=2, n_neg=2, seed=17):
    out = _generated_truth(tac, n_pos, n_neg, seed)
    dc, ec = _deck_counts(tac.get("self_deck"))
    for inp in out:
        if "predicted" not in inp:
            inp["predicted"] = _predict(tac, inp["hand"], dc, ec)
    return out


def _mutate_deck(deck_counts, removed, filler):
    d = Counter(deck_counts)
    for code_s, k in removed.items():
        c = int(code_s)
        if filler is not None:
            d[int(filler)] += k
        d[c] -= k
        if d[c] <= 0:
            d.pop(c, None)
    return d


def validate_round(tactics, subset_docs):
    rows = []
    for tac in tactics:
        if not tac.get("ok"):
            continue
        main_path = tac.get("self_deck")
        if not main_path:
            continue
        dc, ec = _deck_counts(main_path)
        inputs = _removal_inputs(tac)
        sdoc = subset_docs.get(tac.get("case_id"))
        if sdoc and sdoc.get("records"):
            inputs += _subset_inputs(tac, sdoc)
        if not inputs:
            continue
        gen = _generated_inputs(tac)
        for inp in inputs:
            hand = inp["hand"]
            d2 = _mutate_deck(dc, inp.get("removed") or {},
                              inp.get("filler"))
            pred = _predict(tac, hand, d2, ec)
            cls = _classify(pred, inp["engine_ok"], inp, tac)
            rows.append({
                "tactic_id": tac["tactic_id"], "case_id": tac.get("case_id"),
                "source": inp["source"], "mask": inp.get("mask"),
                "removed": inp.get("removed"),
                "hand": sorted(hand), "predicted": bool(pred),
                "engine_ok": bool(inp["engine_ok"]),
                "class": cls, "reason": inp.get("reason"),
                "full_win": inp.get("full_win")})
        for inp in gen:
            hand = inp["hand"]
            pred = _predict(tac, hand, dc, ec)
            cls = _classify(bool(pred), inp["engine_ok"], inp, tac)
            rows.append({
                "tactic_id": tac["tactic_id"], "case_id": tac.get("case_id"),
                "source": inp["source"], "mask": None, "removed": None,
                "hand": sorted(hand), "predicted": bool(pred),
                "engine_ok": bool(inp["engine_ok"]),
                "class": cls, "reason": inp.get("reason"),
                "full_win": None})
    return rows


def _apply_updates(tactics, rows, round_no):
    """Round-1 fixes: relax hand_min on FN, add missing card on FP."""
    updated = []
    by_id = {t.get("tactic_id"): t for t in tactics if t.get("ok")}
    fn = [r for r in rows if r["class"] == "FN"]
    fp_missing = [r for r in rows if r["class"] == "FP_missing_hand_card"]
    edits = []
    for r in fn:
        t = by_id[r["tactic_id"]]
        hand = Counter(r["hand"])
        cl = (t.get("clauses") or [t])[0]
        hm = dict(cl.get("hand_min") or t.get("hand_min") or {})
        for code, need in list(hm.items()):
            if hand.get(int(code), 0) < int(need):
                edits.append({"tactic_id": r["tactic_id"], "op": "relax",
                              "code": int(code), "old_need": int(need),
                              "new_need": hand.get(int(code), 0),
                              "round": round_no})
                if hand.get(int(code), 0) == 0:
                    hm.pop(code, None)
                else:
                    hm[code] = hand.get(int(code))
        cl["hand_min"] = hm
        t["hand_min"] = hm
    for r in fp_missing:
        t = by_id[r["tactic_id"]]
        codes = [int(m.group(1)) for m in re.finditer(
            r"c(\d+)@p\d+:2:", r["reason"] or "")]
        hand = Counter(r["hand"])
        for code in codes:
            if code in hand:
                continue
            cl = (t.get("clauses") or [t])[0]
            hm = dict(cl.get("hand_min") or t.get("hand_min") or {})
            if int(code) in hm:
                continue
            hm[int(code)] = 1
            cl["hand_min"] = hm
            t["hand_min"] = hm
            edits.append({"tactic_id": r["tactic_id"], "op": "add",
                          "code": int(code), "new_need": 1,
                          "round": round_no})
    return edits


def summarize(rows):
    counts = Counter(r["class"] for r in rows)
    n = len(rows)
    tp = counts["TP"]
    tn = counts["TN"]
    fp = counts["FP_route_failure"] + counts["FP_missing_hand_card"] + \
        counts["FP_route_or_other"]
    fn = counts["FN"]
    unk = counts["UNKNOWN"]
    known = tp + tn + fp + fn
    return {
        "n": n, "counts": dict(counts),
        "tp": tp, "tn": tn, "fp": fp, "fn": fn, "unknown": unk,
        "known": known,
        "accuracy_known": round((tp + tn) / known, 4) if known else None,
        "fp_rate_known": round(fp / known, 4) if known else None,
        "fn_rate_known": round(fn / known, 4) if known else None,
        "tp_rate_predicted_true": round(tp / (tp + fp), 4)
        if (tp + fp) else None,
        "tn_rate_predicted_false": round(tn / (tn + fn), 4)
        if (tn + fn) else None,
        "coverage_observed": round(known / n, 4) if n else None,
        "unknown_frac": round(unk / n, 4) if n else None,
    }


def run_validation(iterations=2):
    db = paths.read_json(paths.OUT / "tactics_db.json")
    tactics = db["tactics"]
    subset_docs = {}
    for p in sorted(paths.OUT.glob("subsets_*.json")):
        doc = paths.read_json(p)
        subset_docs[doc["case_id"]] = doc
    rounds = []
    all_edits = []
    for rd in range(1, iterations + 1):
        t0 = time.perf_counter()
        rows = validate_round(tactics, subset_docs)
        summ = summarize(rows)
        edits = _apply_updates(tactics, rows, rd) if rd < iterations else []
        all_edits.extend(edits)
        rounds.append({
            "round": rd, "summary": summ,
            "rows": rows, "edits": edits,
            "elapsed_sec": round(time.perf_counter() - t0, 2)})
    paths.write_json(paths.OUT / "constraint_validation.json", {
        "rounds": rounds, "edits": all_edits})
    paths.write_json(paths.OUT / "tactics_db_refined.json",
                     {"n": len(tactics), "tactics": tactics})
    return {"rounds": [r["summary"] for r in rounds], "edits": all_edits}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--iterations", type=int, default=2)
    a = p.parse_args(argv)
    print(json.dumps(run_validation(a.iterations), ensure_ascii=False,
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
