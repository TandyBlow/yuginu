"""P9 counterfactual validation of generated decks under perturbations."""
import json
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r255 import deckbuild as DB

from . import build_core as BC, deck_verify as DV, handeval as HE, paths as P
from . import recipes as RC
from .acceptance_util import (_build_quiet, _load_deck, _metrics,  # noqa
                              _natural_check)


def run_deck(name, seed=259, copies_card=None):
    t0 = time.perf_counter()
    rec, tactics = _load_deck(name)
    index = BC.load_index(rec.get("pool"))
    if not tactics or not rec.get("ok"):
        return {"deck": name, "ok": False, "reason": "no_tactics_or_bad_deck"}
    main_c = Counter({int(k): int(v) for k, v in rec["main_counts"].items()})
    extra_c = Counter({int(k): int(v) for k, v in rec["extra_counts"].items()})
    orig = _metrics(main_c, extra_c, tactics, index)
    out = {"deck": name, "pool": rec.get("pool"),
           "target": rec.get("target"), "variant": rec.get("variant"),
           "tactics": [t.get("id") for t in tactics],
           "baseline": orig,
           "n_hands": (rec.get("hand_classes") or {}).get("n_hands"),
           "hand_class_counts": (rec.get("hand_classes") or {}).get("counts"),
           "natural_200": _natural_check(rec, index, tactics, seed)}
    # CF1: delete each core tactic component
    cf_del = []
    for t in tactics:
        rest = [x for x in tactics if x.get("id") != t.get("id")]
        if not rest:
            cf_del.append({"removed": t.get("id"), "result": {"ok": False,
                                                               "reason": "no_tactics_left"}})
            continue
        r = _build_quiet(index, rest, name + "_cf_del",
                         variant="primary", seed=seed,
                         target=rec.get("target"),
                         max_copies=rec.get("max_copies", 3))
        cf_del.append({"removed": t.get("id"), "result": r})
    out["cf_delete_component"] = cf_del
    # CF2: disable each verified pair's dependency (twin B key card)
    twins = DB.neutral_fillers()[:1]
    twin = int(twins[0]) if twins else 81170358
    cf_dep = []
    by_id = {t.get("id"): t for t in tactics}
    for pv in rec.get("pair_verification") or ():
        if not pv.get("ok"):
            continue
        pb = pv.get("pair") or [None, None]
        tb = by_id.get(pb[1])
        if tb is None:
            continue
        key = tb.get("starter")
        if key is None or key not in main_c:
            key = next((c for c in (tb.get("cards") or {}).get("named") or ()
                        if c in main_c), None)
        if key is None:
            continue
        mod = Counter(main_c)
        n = mod.get(int(key), 0)
        mod[int(key)] = 0
        mod[twin] += n
        mod = Counter({k: v for k, v in mod.items() if v > 0})
        cf_dep.append({"pair": pb, "replaced": int(key), "twin": twin,
                       "metrics": _metrics(mod, extra_c, tactics, index),
                       "joint_counterfactual": pv.get("counterfactual")})
    out["cf_disable_dependency"] = cf_dep
    # CF3: disable cross-theme transfer
    r = _build_quiet(index, tactics, name + "_cf_theme",
                     variant="single_theme", seed=seed,
                     target=rec.get("target"),
                     max_copies=rec.get("max_copies", 3))
    out["cf_no_cross_theme"] = r
    # CF4: keep base identity, vanilla-twin effects
    mod = Counter(main_c)
    core_cids = [c for t in tactics for c in RC.tactic_req(t)[0]]
    for c in sorted(set(core_cids)):
        if c in mod:
            n = mod.pop(c)
            mod[twin] += n
    out["cf_vanilla_identity"] = {
        "metrics": _metrics(mod, extra_c, tactics, index),
        "note": "named tactic cards replaced by no-effect normal twin of "
                "same count; base card identity kept as body"}
    # CF5: delete Link monsters from extra
    link_c = [c for c in extra_c if C.type_bits(c) & C.TYPE_LINK]
    ex2 = Counter({c: n for c, n in extra_c.items() if c not in set(link_c)})
    out["cf_no_link_extra"] = {
        "removed_links": link_c,
        "metrics": _metrics(main_c, ex2, tactics, index)}
    # CF6: copies sweep 0..3 for one core component
    if copies_card is None:
        v = (rec.get("counts_optimization") or {}).get("variable_cards") or []
        copies_card = int(v[0]) if v else int(next(iter(main_c)))
    sweep = []
    for k in range(0, 4):
        r = _build_quiet(index, tactics, name + "_cf_copy%d" % k,
                         variant="primary", seed=seed,
                         target=rec.get("target"),
                         max_copies=rec.get("max_copies", 3),
                         fixed_counts={int(copies_card): k})
        sweep.append({"copies": k, "result": r})
    out["cf_copies_sweep"] = {"card": int(copies_card),
                              "name": P.card_name(copies_card),
                              "rows": sweep}
    # CF7: multi-axis vs each single-axis
    singles = {}
    for t in tactics[:4]:
        r = _build_quiet(index, [t], name + "_cf_single",
                         variant="primary", seed=seed,
                         target=rec.get("target"),
                         max_copies=rec.get("max_copies", 3))
        singles[t.get("id")] = r
    out["cf_multi_vs_single"] = singles
    # CF8: allow vs disallow shared resources (pair-only comparison)
    shared = {}
    for pv in rec.get("pair_verification") or ():
        pb = pv.get("pair") or [None, None]
        ta, tb = by_id.get(pb[0]), by_id.get(pb[1])
        if ta is None or tb is None:
            continue
        both = HE.exact_metrics(main_c, extra_c, [ta, tb], index=index)
        shared[str(pb)] = {
            "allowed_same_hand": {"p_combo": round(both["p_combo"], 4),
                                  "p_multi_line": round(both["p_multi_line"], 4)},
            "engine_joint_ok": bool(pv.get("ok")),
        }
    out["cf_shared_resources"] = shared
    out["elapsed_s"] = round(time.perf_counter() - t0, 2)
    P.ensure(P.ACCEPT)
    P.write_json(P.ACCEPT / (name + ".json"), out)
    return out


def run_all(names=None, seed=259):
    if names is None:
        idxp = P.OUT / "experiments" / "exp_decks.json"
        doc = P.read_json(idxp) if idxp.exists() else {}
        names = [v.get("name") for v in (doc.get("decks") or {}).values()
                 if v.get("ok") and v.get("name")]
    rows = []
    for n in names:
        try:
            r = run_deck(n, seed=seed)
        except Exception as exc:
            r = {"deck": n, "ok": False,
                 "error": type(exc).__name__ + ":" + str(exc)}
        rows.append(r)
        if r.get("baseline"):
            print("ACC %-22s combo=%.3f->del=%s theme=%s twin=%.3f copies=%s"
                  % (n, r["baseline"]["p_combo"],
                     [x["result"].get("metrics", {}).get("p_combo")
                      for x in r["cf_delete_component"][:2]],
                     (r.get("cf_no_cross_theme") or {}).get("metrics", {}).get("p_combo"),
                     r["cf_vanilla_identity"]["metrics"]["p_combo"],
                     [(x["copies"], x["result"].get("metrics", {}).get("p_combo"))
                      for x in r["cf_copies_sweep"]["rows"]]), flush=True)
    P.write_json(P.ACCEPT / "index.json",
                 {"seed": seed, "decks": [
                     {k: v for k, v in r.items() if k != "natural_200"}
                     for r in rows]})
    return rows
