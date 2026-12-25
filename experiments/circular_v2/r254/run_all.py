from collections import Counter, defaultdict
import time
from experiments.circular_v2.r254 import paths as P, profile as PR, relations as REL, axes as AX
from experiments.circular_v2.r254 import counterfactual as CF, multiprob as MP, hosts as H, extract as EX
from experiments.circular_v2.r254 import tactics as TA, compat as CP, engine_cases as EC
P.ensure()

t = time.time()
cases = EC.run_all()
eng = {"cases": {c["id"]: c for c in cases}, "sec": round(time.time() - t, 2),
       "n": len(cases), "n_ok": sum(1 for c in cases if c.get("ok"))}
P.write_json(P.OUT / "engine_cases_results.json", eng)
print("engine", eng["n_ok"], "/", eng["n"], eng["sec"],
      [c["id"] for c in cases if not c.get("ok")])

reports = {}
decks = {k: P.read_ydk(P.R23_DECKS / f)
         for k, f in (("vs", "vs.ydk"), ("yaosheng", "yaosheng.ydk"),
                      ("zhanji", "zhanji.ydk"))}
graphs = {}
axes_res = {}
for k in ("vs", "yaosheng"):
    t0 = time.time()
    g = REL.build_graph(decks[k])
    t1 = time.time()
    ax = AX.discover_axes(decks[k], g)
    t2 = time.time()
    graphs[k], axes_res[k] = g, ax
    reports[k] = {
        "deck": str(P.R23_DECKS / f"{k}.ydk"),
        "main_size": len(decks[k]["main"]), "extra_size": len(decks[k]["extra"]),
        "graph_stats": g["stats"], "axes": ax["axes"],
        "material_candidates": ax.get("material_candidates", []),
        "axis_stats": ax["stats"],
        "timing_sec": {"graph": round(t1 - t0, 2), "axes": round(t2 - t1, 2)}}
    print(k, "graph", g["stats"]["relations"], "axes", ax["stats"])

t0 = time.time()
g = REL.build_graph(decks["zhanji"])
t1 = time.time()
sol = []
for tgt in (88021907, 85692042):
    sol.append(TA.solve_target(decks["zhanji"], tgt, max_hand=2,
                               budget=20000, max_solutions=6, verify=True))
solver = {"results": sol, "stats": {
    "targets": 2, "compiled": sum(x["n_compiled"] for x in sol),
    "verified": sum(1 for x in sol for q in x["tactics"]
                    if q["status"] == "engine_verified"),
    "sec": round(time.time() - t1, 2)}}
t2 = time.time()
ax = AX.discover_axes(decks["zhanji"], g, solver=solver)
t3 = time.time()
graphs["zhanji"], axes_res["zhanji"] = g, ax
reports["zhanji"] = {
    "deck": str(P.R23_DECKS / "zhanji.ydk"),
    "main_size": len(decks["zhanji"]["main"]),
    "extra_size": len(decks["zhanji"]["extra"]),
    "graph_stats": g["stats"], "axes": ax["axes"],
    "material_candidates": ax.get("material_candidates", []),
    "axis_stats": ax["stats"],
    "solver": {k: v for k, v in solver.items() if k != "results"},
    "solver_results": [
        {"target": r["target"], "name": r["name"], "solver_ok": r["solver_ok"],
         "n_solutions": r["n_solutions"], "n_compiled": r["n_compiled"],
         "tactics": [
             {"tactic_id": q.get("tactic_id"), "plan_hash": q.get("plan_hash"),
              "cards": q.get("cards"), "hand_req": q.get("hand_req"),
              "extra_req": q.get("extra_req"), "outputs": q.get("outputs"),
              "status": q.get("status"), "steps": q.get("steps"),
              "engine": q.get("engine"), "source": q.get("source")}
             for q in r["tactics"]]}
        for r in sol],
    "timing_sec": {"graph": round(t1 - t0, 2), "axes": round(t3 - t2, 2)}}
reports["zhanji"]["axis_components"] = {
    a["id"]: EX.extract_axis_components(a) for a in ax["axes"]}
reports["zhanji"]["mathmech_compression"] = EX.mathmech_compression()
P.write_json(P.OUT / "zhanji_axis_report.json", reports["zhanji"])
print("zhanji axes", ax["stats"], "solver", solver["stats"])


def interconv(deck, g, ax):
    allc = sorted(set(deck["main"]) | set(deck["extra"]))
    sc = {c: set(PR.profile(c)["setcodes"]) for c in allc}
    yao = {c for c in allc if 472 in sc[c] and 462 not in sc[c]}
    yu = {c for c in allc if 462 in sc[c] and 472 not in sc[c]}
    bridge = {c for c in allc if 472 in sc[c] and 462 in sc[c]}
    cross = []
    shared = defaultdict(set)
    for r in g["relations"]:
        p, c = r["provider"], r["consumer"]
        if r["type"] == "lock_conflict":
            continue
        d = None
        if p in yao and c in yu:
            d = "yao->yu"
        elif p in yu and c in yao:
            d = "yu->yao"
        if d:
            shared[c].add(p)
            cross.append({"type": r["type"], "direction": d, "provider": p,
                          "consumer": c, "via": r["via_effect"],
                          "consumer_name": P.name(c),
                          "provider_name": P.name(p)})
    dirs = Counter((x["direction"], x["type"]) for x in cross)
    sub = []
    for a in ax["axes"]:
        cs = set(a["cards"])
        sub.append({"axis_id": a["id"], "kind": a["meta"]["kind"],
                    "cards": sorted(cs), "in_yao": sorted(cs & yao),
                    "in_yu": sorted(cs & yu), "bridge": sorted(cs & bridge)})
    return {
        "series_sets": {"yaosheng": sorted(yao), "yushen": sorted(yu),
                        "bridge": sorted(bridge)},
        "bridge_names": [P.name(c) for c in sorted(bridge)],
        "directed_cross_relation_counts": {"%s:%s" % k: v
                                           for k, v in dirs.items()},
        "cross_relations": cross[:80], "n_cross_relations": len(cross),
        "shared_targets_across_systems": {str(k): sorted(v)
                                          for k, v in shared.items()},
        "subaxes": sub,
        "one_way_vs_two_way": {
            "yao_to_yu": sum(v for k, v in dirs.items() if k[0] == "yao->yu"),
            "yu_to_yao": sum(v for k, v in dirs.items() if k[0] == "yu->yao")},
        "entry_actions": [
            {"provider": x["provider"], "card": x["provider_name"],
             "type": x["type"], "consumer": x["consumer"],
             "target": x["consumer_name"]}
            for x in cross if x["direction"] == "yao->yu"][:10],
        "note": "direction counts from generic resource graph relations; "
                "no hand-written interconversion rule"}


reports["yaosheng"]["interconversion"] = interconv(
    decks["yaosheng"], graphs["yaosheng"], axes_res["yaosheng"])
P.write_json(P.OUT / "yaosheng_axis_report.json", reports["yaosheng"])
from .report_vs import attach_vs

vs = reports["vs"]
attach_vs(vs, decks["vs"], axes_res["vs"], eng)
db = P.read_json(P.TACTICS_DB)
tactics = db["tactics"]
d12 = P.read_ydk(P.R253_OUT / "budget_le_12.ydk")
dc = Counter(int(x) for x in d12["main"])
ec = Counter(int(x) for x in d12["extra"])
pp = {}
for i, j in [(0, 1), (0, 2), (0, 3), (1, 2), (2, 3)]:
    try:
        pp["%s|%s" % (tactics[i]["id"], tactics[j]["id"])] = \
            MP.pair_probabilities(dc, ec, tactics[i], tactics[j])
    except Exception as exc:
        pp["%s|%s" % (tactics[i]["id"], tactics[j]["id"])] = {
            "error": type(exc).__name__ + ":" + str(exc)}
P.write_json(P.OUT / "multiprob_report.json", {
    "schema": "r254_multiprob_v1",
    "f5_ff_vectors": vs["F5_copy_table"],
    "budget_le_12_pairs": pp,
    "tactics_db_version": db.get("version"), "n_tactics": len(tactics),
    "note": "pair_probabilities exact over 5-card multisets; selectable "
            "vs joint same-route distinguished"})
print("multiprob pairs", {
    k: {kk: round(vv, 4) if isinstance(vv, float) else vv
        for kk, vv in v.items() if kk.startswith("P_")}
    for k, v in pp.items() if "P_A" in v})
comp = {}
for k in ("vs", "yaosheng", "zhanji"):
    mat = CP.compatibility_matrix(axes_res[k]["axes"], graphs[k])
    nonempty = [p for p in mat["pairs"]
                if any(v["present"] for v in p["relations"].values())]
    comp[k] = {
        "present_counts": mat["present_counts"], "n_pairs": len(mat["pairs"]),
        "n_nonempty_pairs": len(nonempty),
        "pairs_nonempty": nonempty[:120],
        "axes": [{"id": a["id"], "kind": a["meta"]["kind"],
                  "target": a["meta"].get("target"),
                  "enabler": a["meta"].get("enabler"),
                  "searcher": a["meta"].get("searcher")}
                 for a in axes_res[k]["axes"]]}
P.write_json(P.OUT / "compat_report.json",
             {"schema": "r254_compat_v1", "decks": comp})
ci = PR.profile.cache_info()
pools = P.read_json(P.OUT / "cross_archetype_results.json")
perf = {"schema": "r254_perf_v1",
        "profile_cache": {"hits": ci.hits, "misses": ci.misses,
                          "maxsize": ci.maxsize, "currsize": ci.currsize},
        "decks": {k: reports[k]["timing_sec"]
                  for k in ("vs", "yaosheng", "zhanji")},
        "engine_sec": eng["sec"],
        "zhanji_solver_sec": reports["zhanji"]["solver"]["stats"]["sec"],
        "pool_results": {sz: {
            "pool_size": pools[sz]["pool_size"],
            "timing": pools[sz]["timing_sec"],
            "n_candidates": pools[sz]["n_candidates"],
            "graph_stats": pools[sz]["graph_stats"]}
            for sz in ("50", "100", "200")},
        "notes": "cache_info after all runs in this process; cross-process cache is cold"}
P.write_json(P.OUT / "perf.json", perf)
print("compat", {k: v["present_counts"] for k, v in comp.items()})
from . import boundary as BD
bo = BD.evaluate()
print("boundary", bo["summary"])
