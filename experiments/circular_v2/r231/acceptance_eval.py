"""R23.1 formal acceptance evaluation (frozen expectations unchanged)."""
import json
import time

from . import decks as DK
from . import eval_helpers as EH
from . import paths
from . import role_v2 as R

ACCEPT = paths.OUT / "acceptance_r231"


def _load(name):
    return json.loads((ACCEPT / name).read_text(encoding="utf-8"))


def _analyze(cid, deck_name, cache):
    key = (int(cid), deck_name)
    if key not in cache:
        t0 = time.perf_counter()
        res = R.analyze_card(int(cid), DK.load_deck(deck_name), depth=4,
                             budget=180)
        res["elapsed_s"] = round(time.perf_counter() - t0, 4)
        cache[key] = res
    return cache[key]


def _row(entry, analysis, roles):
    exp_p = list(entry.get("expected_present", entry.get("present", [])))
    exp_a = list(entry.get("expected_absent", entry.get("absent", [])))
    cats = sorted(set(exp_p) | set(exp_a))
    miss = [c for c in exp_p if not EH.has_role(roles, c)]
    bad = [c for c in exp_a if EH.has_role(roles, c)]
    ctx = entry.get("context")
    exhausted = any((v or {}).get("budget_exhausted") or
                    (v or {}).get("depth_exhausted")
                    for v in (analysis.get("contexts") or {}).values())
    unknown = bool(analysis.get("static", {}).get(
        "semantic_status") not in (None, "ok") or exhausted)
    return {
        "case": entry.get("case"), "cid": entry["cid"],
        "name": analysis.get("name"), "deck": entry["deck"],
        "context": ctx, "roles": sorted(roles),
        "expected_present": exp_p, "expected_absent": exp_a,
        "missing": miss, "unexpected": bad, "passed": not miss and not bad,
        "unknown": unknown,
        "semantic_status": analysis.get("static", {}).get(
            "semantic_status"),
        "budget_exhausted": exhausted,
        "nodes": sum((v or {}).get("nodes") or 0
                     for v in (analysis.get("contexts") or {}).values()),
        "elapsed_s": analysis.get("elapsed_s"),
        "_cats": cats,
    }


def evaluate():
    user = _load("user_cases_r231.json")["cards"]
    held = _load("heldout_r231.json")["entries"]
    cache = {}
    user_rows = []
    for e in user:
        a = _analyze(e["cid"], e["deck"], cache)
        roles = EH.context_roles(a, e.get("context"))
        user_rows.append(_row(e, a, roles))
    held_rows = []
    for e in held:
        a = _analyze(e["cid"], e["deck"], cache)
        roles = set(a.get("roles") or ())
        held_rows.append(_row(e, a, roles))
    disputed = [dict(r, disputed=True)
                for r, e in zip(held_rows, held) if e.get("disputed")]
    non_disp = [dict(r, disputed=False)
                for r, e in zip(held_rows, held) if not e.get("disputed")]
    return {
        "user": user_rows, "heldout_all": held_rows,
        "heldout_non_disputed": non_disp, "heldout_disputed": disputed,
        "analyzed_cards": len(cache),
    }


def summarize(result):
    user = result["user"]
    nd = result["heldout_non_disputed"]
    dd = result["heldout_disputed"]
    u_cards = {}
    for r in user:
        u_cards.setdefault(str(r["cid"]), []).append(r["passed"])
    return {
        "user": {
            "entries": len(user),
            "passed": sum(r["passed"] for r in user),
            "cards": len(u_cards),
            "cards_all_pass": sum(all(v) for v in u_cards.values()),
            "unknown": sum(r["unknown"] for r in user),
            "role_metrics": EH.all_role_metrics(user),
            "failures": [r for r in user if not r["passed"]],
        },
        "heldout_non_disputed": {
            "entries": len(nd),
            "passed": sum(r["passed"] for r in nd),
            "unknown": sum(r["unknown"] for r in nd),
            "role_metrics": EH.all_role_metrics(nd),
            "failures": [r for r in nd if not r["passed"]],
        },
        "heldout_disputed": {
            "entries": len(dd),
            "passed": sum(r["passed"] for r in dd),
            "failures": [r for r in dd if not r["passed"]],
        },
        "analyzed_cards": result["analyzed_cards"],
    }


def run():
    t0 = time.perf_counter()
    res = evaluate()
    res["summary"] = summarize(res)
    res["elapsed_s"] = round(time.perf_counter() - t0, 3)
    paths.write_json(paths.OUT / "acceptance_r231_results.json", res)
    return res


if __name__ == "__main__":
    out = run()
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
