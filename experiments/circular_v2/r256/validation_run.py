"""Independent acceptance: natural hands + real engine per representative deck."""
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import baseline as BL, constraints as K, deckspace as DS
from . import eval_sem as ES, paths as P, pipeline as PL, pools as PO
from . import tactics_db as TDB, validate as VA


def _arr_from_counts(d):
    return [int(c) for c, n in sorted(d.items()) for _ in range(int(n))]


def _conflict_deck(pool, rules, tactics, sem):
    mains = DS.main_cids(pool)
    extras = DS.extra_cids(pool)
    from experiments.circular_v2.r253 import tactic as T
    matched = set()
    for t in tactics:
        for z in ("H", "D", "E"):
            for s in t.get(z) or ():
                for c in mains:
                    if T.slot_matches(s, c):
                        matched.add(c)
    bad = [c for c in mains if (sem.get(c) or {}).get("brick") or
           (c not in matched and not (sem.get(c) or {}).get("hand_trap"))]
    order = sorted(bad, key=lambda c: (-(C.level(c) or 0), c)) + \
        sorted(mains, key=lambda c: (c in matched, c))
    main = Counter()
    for c in order:
        room = min(DS.cap_for(rules, c) - main.get(c, 0),
                   40 - sum(main.values()))
        if room > 0:
            main[c] += room
        if sum(main.values()) >= 40:
            break
    extra = Counter()
    links = [c for c in extras if C.type_bits(c) & C.TYPE_LINK]
    for c in links:
        if sum(extra.values()) >= 15:
            break
        if DS.cap_for(rules, c) > 0:
            extra[c] = 1
    return main, extra


def run_validation(pool_ref="small", n_hands=200, prefix="exp",
                   only=None):
    p = PO.load_pool(pool_ref)
    db = TDB.ensure(p, target=88021907, granted=17946349)
    sem = ES.build_sem(DS.main_cids(p) + DS.extra_cids(p),
                       cache_name=p.get("name"))
    tactics = PL._filter_pool_tactics(p, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=3)
    groups = {"target": {t["id"] for t in tactics
                         if (t.get("goal") or {}).get("target") == 88021907}}
    P.ensure(P.OUT / "validation")
    decks = []
    for tag, run_name in (("program_A", "%s_A_target_laplace" % prefix),
                          ("program_B", "%s_B_theme_mathmech" % prefix),
                          ("program_C", "%s_C_free" % prefix)):
        rp = P.OUT / "runs" / ("%s.json" % run_name)
        if rp.exists():
            rr = P.read_json(rp)
            decks.append((tag, _arr_from_counts(
                {int(k): int(v) for k, v in rr["main_counts"].items()}),
                _arr_from_counts({int(k): int(v) for k, v in
                                  rr["extra_counts"].items()})))
    human = P.R25_DECKS / "zhanji_r25_40_15.ydk"
    if human.exists():
        h = P.read_ydk(human)
        decks.append(("human_zhanji", h["main"], h["extra"]))
    hist = P.V2 / "r253_results" / "budget_le_20.ydk"
    if hist.exists():
        h = P.read_ydk(hist)
        if len(h["main"]) == 40:
            decks.append(("r253_control", h["main"], h["extra"]))
    cm, ce = _conflict_deck(p, rules, tactics, sem)
    decks.append(("control_brick", _arr_from_counts(cm),
                  _arr_from_counts(ce)))
    rng = __import__("random").Random(777)
    for _ in range(20):
        sd, ok = BL.random_deck(p, rules, rng)
        if ok["ok"]:
            decks.append(("control_random", _arr_from_counts(
                {int(k): int(v) for k, v in sd["main"].items()}),
                _arr_from_counts({int(k): int(v) for k, v in
                                  sd["extra"].items()})))
            break
    if only:
        decks = [d for d in decks if d[0] in set(only)]
    seen = {}
    summary = {}
    for i, (tag, main, extra) in enumerate(decks):
        key = (tuple(sorted(main)), tuple(sorted(extra)))
        if key in seen:
            summary[tag] = {"alias_of": seen[key],
                            "note": "identical deck; not re-run"}
            continue
        seen[key] = tag
        res = VA.validate_deck(tag, main, extra, tactics, sem, p,
                               groups=groups, n_hands=n_hands,
                               seed=4200 + i, max_search_hands=5,
                               search_fallback=True)
        P.write_json(P.OUT / "validation" / ("%s.json" % tag), res)
        summary[tag] = {
            "n_hands": res["n_hands"],
            "static_coverage": res["sampled"]["static_coverage_rate"],
            "engine_ok": res["sampled"]["n_engine_ok"],
            "engine_fail": res["sampled"]["n_engine_fail"],
            "uncovered": res["sampled"]["n_uncovered"],
            "false_negatives": res["false_negative_count"],
            "wall_s": res["wall_s"],
            "cost_probe_first5_s": res["cost_probe_first5_s"],
            "avg_hand_ms": res["avg_hand_ms"],
            "representative_categories": sorted(
                res["representative_hands"].keys()),
        }
    out = {"schema": "r256_validation_summary_v1",
           "pool": p.get("name"), "n_hands_per_deck": n_hands,
           "decks": summary, "elapsed_s": None}
    P.write_json(P.OUT / "validation_summary.json", out)
    return out
