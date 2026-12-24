"""Discovery worker: search one fresh hand, extract and verify a new tactic."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import coverage_match as CM
from ..r19 import tactic_trace as TT
from . import audit_common as AC
from . import paths
from . import plan_extract
from . import plan_model
from . import plan_runner


def _derive_hm(trace, opening_c):
    hm = Counter()
    for st in trace.get("steps") or []:
        if st.get("player") != 1 or st.get("mismatch"):
            continue
        parsed = plan_model.parse_label(st.get("label", ""), 1)
        stepc = Counter()
        for c in parsed.get("cards") or []:
            if c.get("loc") == 2 and c.get("player", 1) == 1:
                stepc[int(c["code"])] += 1
        if not stepc:
            for c in st.get("chosen_cards") or []:
                info = c.get("info") or {}
                if info.get("player") == 1 and info.get("location") == 2:
                    stepc[int(c["code"])] += 1
        for code, n in stepc.items():
            hm[code] = max(hm[code], n)
    hm = {c: min(n, opening_c.get(c, 0)) for c, n in hm.items()
          if opening_c.get(c, 0) > 0}
    if not hm:
        hm = dict(opening_c)
    total = sum(hm.values())
    while total > 6:
        c = max(hm, key=lambda x: (hm[x], x))
        hm[c] -= 1
        if hm[c] <= 0:
            del hm[c]
        total -= 1
    return hm


def discover_task(task):
    t0 = time.perf_counter()
    cp = Path(task["cache_path"])
    if cp.exists() and not task.get("force"):
        return paths.read_json(cp)
    corpus = shared_corpus_instance()
    spec, meta = AC.build_spec(task["self_deck"], task["opp_deck"], task["seed"])
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    rec = {"seed": task["seed"], "category": task["category"],
           "strategy": task["strategy"], "budget": task["budget"],
           "time_limit": task["time_limit"], "win": False,
           "status": None, "new_tactic": None}
    sr = run_search(spec, prefix=root, player=1, algo="H1",
                    budget=int(task["budget"]),
                    time_limit=float(task["time_limit"]),
                    information_mode="public_info", verify=True,
                    corpus=corpus)
    rep = sr.get("independent_replay") or {}
    win = bool(sr.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    rec.update(status=sr.get("status"), win=win,
               expansions=(sr.get("stats") or {}).get("decision_expansions"),
               elapsed_sec=(sr.get("stats") or {}).get("elapsed_sec"))
    if win:
        route = list(sr.get("route") or [])
        trace = TT.trace_route(spec, route, viewer=1, corpus=corpus)
        opening = [int(c) for c in meta["expected_self_opening"]] + \
            [int(meta["expected_next_draw_self"])]
        opening_c = Counter(opening)
        hm = _derive_hm(trace, opening_c)
        clause = {"hand_min": hm, "hand_roles": [], "generic_costs": [],
                  "deck_min": {}, "extra_min": {}}
        digest = paths.sha_obj(route)
        tid = "T_disc_" + paths.sha_obj(
            {"seed": task["seed"], "digest": digest,
             "hm": sorted(hm.items())})[:16]
        tactic = {
            "tactic_id": tid, "ok": True, "source_route_digest": digest,
            "case_id": f"disc_{task['seed']}", "deck_group": task.get("group"),
            "self_deck": task["self_deck"], "opp_deck": task["opp_deck"],
            "opening_hand": opening, "viewer": 1,
            "clauses": [clause], "hand_min": hm, "hand_roles": [],
            "deck_min": {}, "extra_min": {}, "random_required": False,
            "resources": {"generic_costs": []},
            "dependencies": [], "plan": {"route": route,
                                         "root_prefix_len": len(root),
                                         "route_len": len(route), "win": True},
            "provenance": {"source": "active_discovery",
                           "seed": task["seed"], "strategy": task["strategy"],
                           "category": task["category"]},
            "constraint_signature": json.dumps(
                {"hand_min": sorted(hm.items())}, sort_keys=True),
        }
        plan = plan_extract.build_plan(tactic, corpus=corpus, trace=trace)
        if plan.get("ok"):
            pr = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                                      tier="T1", max_nodes=200,
                                      time_limit=4.0, corpus=corpus)
            vok = bool(pr.get("ok") and
                       (pr.get("verified") or {}).get("ok"))
            tactic["plan"] = {"route": route, "ops": plan["ops"],
                              "plan_id": plan["plan_id"],
                              "plan_sha256": plan["plan_sha256"],
                              "root_prefix_len": len(root),
                              "route_len": len(route), "win": True,
                              "verified_instance": vok}
            tactic["verified_instance"] = vok
            if vok:
                rec["new_tactic"] = tactic
    rec["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(rec, ensure_ascii=False, default=str),
                  encoding="utf-8")
    return rec


def _match_new(tactic, hand, deck_c, extra_c):
    hc = Counter(int(c) for c in hand)
    return any(CM.hand_clause_ok(dict(cl), hc, deck_c, extra_c)
               for cl in tactic.get("clauses") or [])


def _t1_transfer(task):
    corpus = shared_corpus_instance()
    spec, _meta = AC.build_spec(task["self_deck"], task["opp_deck"],
                                task["seed"])
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    plan = task["plan"]
    r = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                             tier="T1", max_nodes=200, time_limit=4.0,
                             corpus=corpus)
    return {"seed": task["seed"], "status": r.get("status"),
            "ok": bool(r.get("ok")),
            "verified_ok": bool((r.get("verified") or {}).get("ok"))
            if r.get("ok") else False,
            "failure_class": r.get("failure_class")}
