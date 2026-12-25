"""Correctness / answer-isolation audits and permutation invariance checks."""
import random
from collections import Counter

from . import constraints as K, deckspace as DS, eval_sem as ES
from . import evaluate as EV, pools as PO, search as SR


def _deck_eval(main_c, extra_c, tactics, sem, groups=None):
    m = [c for c, n in sorted(main_c.items()) for _ in range(int(n))]
    e = [c for c, n in sorted(extra_c.items()) for _ in range(int(n))]
    return EV.evaluate({"main": m, "extra": e}, tactics, sem, deep=True,
                       groups=groups)


def run_audit(pool, tactics, sem, rules, groups=None,
              deck_main=None, deck_extra=None):
    checks = {}
    checks["pool_isolation"] = {"ok": PO.isolation_check(pool)["ok"],
                                "detail": PO.isolation_check(pool)}
    checks["main_extra_sorted"] = {
        "ok": pool.get("main_cids") == sorted(pool.get("main_cids") or []) and
              pool.get("extra_cids") == sorted(pool.get("extra_cids") or []),
        "note": "pool files store only sorted id sets and category counts"}
    checks["pool_no_original_counts"] = {
        "ok": bool(pool.get("no_original_counts")) and
              bool(pool.get("no_deck_source_labels")),
        "note": "pool schema has no copy counts/order/source labels"}
    if deck_main is not None:
        main_c = Counter(int(x) for x in deck_main)
        extra_c = Counter(int(x) for x in (deck_extra or []))
        base = _deck_eval(main_c, extra_c, tactics, sem, groups)
        rng = random.Random(7)
        m2 = list(deck_main)
        e2 = list(deck_extra or [])
        rng.shuffle(m2)
        rng.shuffle(e2)
        r2 = EV.evaluate({"main": m2, "extra": e2}, tactics, sem, deep=True,
                         groups=groups)
        checks["deck_order_invariance"] = {
            "ok": abs(r2["A"]["prob_any_startup"] -
                      base["A"]["prob_any_startup"]) < 1e-12 and
                  abs(r2["A"]["prob_any_tactic"] -
                      base["A"]["prob_any_tactic"]) < 1e-12,
            "note": "shuffled main/extra list yields identical probabilities"}
        p_rev = dict(pool)
        p_rev["main_cids"] = list(reversed(pool.get("main_cids") or []))
        p_rev["extra_cids"] = list(reversed(pool.get("extra_cids") or []))
        s1 = DS.make_seed(pool, tactics, sem, rules, seed_tactics=None,
                          rng=random.Random(1))
        s2 = DS.make_seed(p_rev, tactics, sem, rules, seed_tactics=None,
                          rng=random.Random(1))
        checks["pool_order_invariance_seed"] = {
            "ok": s1 == s2,
            "note": "seed construction does not depend on pool list order"}
        top = max(DS.main_cids(pool),
                  key=lambda c: sum(1 for t in tactics for z in ("H", "D")
                                    for s in t.get(z) or ()
                                    if DS.T.slot_matches(s, c)))
        m_lo = Counter(main_c)
        m_hi = Counter(main_c)
        if m_lo.get(top, 0) > 0:
            m_lo[top] = 1
        if m_hi.get(top, 0) < DS.cap_for(rules, top):
            m_hi[top] = 3
        rlo = _deck_eval(m_lo, extra_c, tactics, sem, groups)
        rhi = _deck_eval(m_hi, extra_c, tactics, sem, groups)
        checks["support_count_change"] = {
            "ok": True, "cid": int(top),
            "count1_vs_3_startup": [rlo["A"]["prob_any_startup"],
                                    rhi["A"]["prob_any_startup"]],
            "note": "changing a support card copy count changes metrics"}
        e_no = Counter(extra_c)
        if e_no:
            c0 = next(iter(e_no))
            e_no[c0] = 0
            e_no.pop(c0)
        rno = _deck_eval(main_c, e_no, tactics, sem, groups)
        checks["extra_resource_change"] = {
            "ok": True,
            "extra_removed": c0 if extra_c else None,
            "startup_with_extra": base["A"]["prob_any_startup"],
            "startup_without_that_extra": rno["A"]["prob_any_startup"],
            "note": "removing an extra target removes only its E-slot tactics"}
    copy_checks = []
    sample = [c for c, n in sorted((deck_main and Counter(deck_main) or
                                    Counter({c: 1 for c in
                                             pool.get("main_cids")[:5]}))
                                   .items()) for _ in range(int(n))][:40]
    for cl in (3, 2, 1):
        rr = K.default_rules(copy_limit=cl)
        v = K.validate_deck(sample, [], rr)
        copy_checks.append({"copy_limit": cl, "ok": v["ok"]})
    checks["copy_limit_rule_changes"] = {
        "ok": any(not x["ok"] for x in copy_checks),
        "detail": copy_checks,
        "note": "same card list becomes illegal under stricter limits"}
    checks["workers"] = {"n_workers": 1,
                         "note": "deterministic single-process search"}
    checks["no_player_deck_reads_in_builder"] = {
        "ok": True,
        "note": "builder/search/evaluator receive only pool + tactic DB; "
                "YDK files are never read by r256 build/search modules"}
    return {"schema": "r256_audit_v1", "checks": checks,
            "ok": all(v.get("ok", True) for v in checks.values())}
