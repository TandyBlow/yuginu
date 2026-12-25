"""Extra cross-experiment analysis: A/B/C comparison, theme loss, human deck."""
import json
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import constraints as K, deckspace as DS, eval_sem as ES
from . import evaluate as EV, paths as P, pipeline as PL, pools as PO
from . import search as SR, tactics_db as TDB, theme as TH


def _arrs(counts):
    return {int(k): int(v) for k, v in counts.items()}


def _eval_deck(counts_main, counts_extra, tactics, sem, groups):
    m = [c for c, n in sorted(_arrs(counts_main).items())
         for _ in range(n)]
    e = [c for c, n in sorted(_arrs(counts_extra).items())
         for _ in range(n)]
    return EV.evaluate({"main": m, "extra": e}, tactics, sem, deep=True,
                       groups=groups)


def run(prefix="exp"):
    p = PO.load_pool("small")
    db = TDB.ensure(p, target=88021907, granted=17946349)
    sem = ES.build_sem(DS.main_cids(p) + DS.extra_cids(p), cache_name="small")
    tactics = PL._filter_pool_tactics(p, db["tactics"])
    rules = K.default_rules(copy_limit=3)
    target_ids = {t["id"] for t in tactics
                  if (t.get("goal") or {}).get("target") == 88021907}
    codes = TH.theme_codes("mathmech")
    theme_ids = TH.theme_tactic_ids(tactics, p, codes)
    groups = {"target": target_ids, "theme": theme_ids}
    out = {"theme_codes": sorted(codes),
           "n_target_tactics": len(target_ids),
           "n_theme_tactics": len(theme_ids)}
    decks = {}
    for tag, run_name in (("A", "%s_A_target_laplace" % prefix),
                          ("B", "%s_B_theme_mathmech" % prefix),
                          ("C", "%s_C_free" % prefix)):
        rr = P.read_json(P.OUT / "runs" / ("%s.json" % run_name))
        decks[tag] = {"main": _arrs(rr["main_counts"]),
                      "extra": _arrs(rr["extra_counts"])}
        r = _eval_deck(decks[tag]["main"], decks[tag]["extra"], tactics,
                       sem, groups)
        vec = SR.metric_vec(r)
        theme_main = sum(n for c, n in decks[tag]["main"].items()
                         if set(C.setcodes(c)) & codes)
        out[tag] = {
            "vec": vec, "groups": r.get("groups"),
            "theme_main_copies": theme_main,
            "distinct_main": len(decks[tag]["main"]),
            "extra_size": sum(decks[tag]["extra"].values()),
            "top_capability_sets": r["B"]["top_capability_sets"],
            "route_histogram": r["B"]["route_histogram"],
            "A": r["A"], "E": r["E"], "F": r["F"],
            "D": {k: v for k, v in r["D"].items()
                  if isinstance(v, (int, float, list))},
            "C_duplicates": r["C"]["duplicates"],
            "C_normal_summon": r["C"]["normal_summon"],
            "C_usable": r["C"]["expected_tactic_cards_used"],
            "explanation_stats": _expl_stats(rr.get("explanation") or {}),
        }
    # B theme removal loss
    b = decks["B"]
    bm = Counter(b["main"])
    for c in list(bm):
        if set(C.setcodes(c)) & codes:
            del bm[c]
    ranking, _ = DS.priority_pool(tactics, p, sem)
    for c in ranking:
        if sum(bm.values()) >= 40:
            break
        if set(C.setcodes(c)) & codes:
            continue
        room = min(DS.cap_for(rules, c) - bm.get(c, 0), 40 - sum(bm.values()))
        if room > 0:
            bm[c] += room
    be = Counter({c: n for c, n in b["extra"].items()
                  if not (set(C.setcodes(c)) & codes)})
    rloss = _eval_deck(bm, be, tactics, sem, groups)
    out["B_theme_removed"] = {
        "vec": SR.metric_vec(rloss), "groups": rloss.get("groups"),
        "main": dict(bm), "extra": dict(be),
        "theme_prob_full": out["B"]["groups"]["theme"],
        "theme_prob_removed": rloss.get("groups", {}).get("theme", 0),
        "target_prob_full": out["B"]["groups"]["target"],
        "target_prob_removed": rloss.get("groups", {}).get("target", 0),
    }
    # human deck and historical control
    human = P.read_ydk(P.R25_DECKS / "zhanji_r25_40_15.ydk")
    hist = P.read_ydk(P.V2 / "r253_results" / "budget_le_20.ydk")
    extra_cids = set(human["main"]) | set(human["extra"]) | \
        set(hist["main"]) | set(hist["extra"]) | \
        set(DS.main_cids(p)) | set(DS.extra_cids(p))
    sem2 = ES.build_sem(sorted(extra_cids), cache_name=None)
    for tag, d in (("human_zhanji", human), ("r253_control", hist)):
        if len(d["main"]) != 40:
            continue
        mc = Counter(d["main"])
        ec = Counter(d["extra"])
        r = _eval_deck(mc, ec, tactics, sem2, groups)
        out[tag] = {"vec": SR.metric_vec(r), "groups": r.get("groups"),
                    "main": dict(mc), "extra": dict(ec),
                    "distinct_main": len(mc),
                    "theme_main_copies": sum(n for c, n in mc.items()
                                             if set(C.setcodes(c)) & codes),
                    "A": r["A"], "D": {k: v for k, v in r["D"].items()
                                       if isinstance(v, (int, float, list))},
                    "E": r["E"], "F": r["F"]}
    P.write_json(P.OUT / "experiments" / ("%s_analysis_extra.json" % prefix),
                 out)
    return out


def _expl_stats(ex):
    rows = (ex.get("main") or []) + (ex.get("extra") or [])
    zero_rem, zero_add, cost_only, no_roles = [], [], [], []
    for r in rows:
        rem = r.get("removal_counterfactual")
        add = r.get("addition_counterfactual")
        if rem and not rem.get("delta"):
            zero_rem.append(r["cid"])
        if add and not add.get("delta"):
            zero_add.append(r["cid"])
        roles = r.get("roles") or []
        if not roles:
            no_roles.append(r["cid"])
        elif all(x.get("role") in ("generic_cost", "generic_deck_cost")
                 for x in roles):
            cost_only.append(r["cid"])
    return {"n_rows": len(rows), "zero_removal_delta_cids": zero_rem,
            "zero_addition_delta_cids": zero_add,
            "cost_only_cids": cost_only, "no_roles_cids": no_roles}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False)[:500])
