"""Iteration worker: evaluate one fresh opening and optionally extract a tactic."""
import json
import time
from collections import Counter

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

G = {}


def init_iter(tactics, new_plans):
    AC.init_worker()
    st = AC.state()
    G["tactics"] = tactics
    G["plans"] = dict(st["plans"])
    G["plans"].update(new_plans or {})
    G["corpus"] = st["corpus"]


def _plan_for(tid, tactic=None):
    if tid in G["plans"]:
        return G["plans"][tid]
    if tactic and (tactic.get("plan") or {}).get("ops"):
        return tactic["plan"]
    return None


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


def _extract(spec, meta, route, root_len, task, corpus):
    trace = TT.trace_route(spec, route, viewer=1, corpus=corpus)
    opening = [int(c) for c in meta["expected_self_opening"]] + [
        int(meta["expected_next_draw_self"])]
    hm = _derive_hm(trace, Counter(opening))
    digest = paths.sha_obj(route)
    tid = "T_iter_" + paths.sha_obj(
        {"seed": task["seed"], "digest": digest,
         "hm": sorted(hm.items())})[:16]
    clause = {"hand_min": hm, "hand_roles": [], "generic_costs": [],
              "deck_min": {}, "extra_min": {}}
    tactic = {
        "tactic_id": tid, "ok": True, "source_route_digest": digest,
        "case_id": f"iter_{task['profile']}_{task['seed']}",
        "deck_group": task.get("group"), "self_deck": task["self_deck"],
        "opp_deck": task["opp_deck"], "opening_hand": opening, "viewer": 1,
        "clauses": [clause], "hand_min": hm, "hand_roles": [],
        "deck_min": {}, "extra_min": {}, "random_required": False,
        "resources": {"generic_costs": []}, "dependencies": [],
        "plan": {"route": route, "root_prefix_len": root_len,
                 "route_len": len(route), "win": True},
        "provenance": {"source": "iteration_fresh_eval", "seed": task["seed"],
                       "variant": task.get("variant")},
        "constraint_signature": json.dumps({"hand_min": sorted(hm.items())},
                                           sort_keys=True)}
    plan = plan_extract.build_plan(tactic, corpus=corpus, trace=trace)
    if not plan.get("ok"):
        return None
    pr = plan_runner.run_plan(spec, plan, viewer=1,
                              root_prefix=prefix_to_turn(
                                  spec, player=1,
                                  corpus=corpus).get("prefix") or [],
                              tier="T1", max_nodes=200, time_limit=4.0,
                              corpus=corpus)
    vok = bool(pr.get("ok") and (pr.get("verified") or {}).get("ok"))
    tactic["plan"] = {"route": route, "ops": plan["ops"],
                      "plan_id": plan["plan_id"],
                      "plan_sha256": plan["plan_sha256"],
                      "root_prefix_len": root_len, "route_len": len(route),
                      "win": True, "verified_instance": vok}
    tactic["verified_instance"] = vok
    return tactic if vok else None


def eval_task(task):
    t0 = time.perf_counter()
    corpus = G["corpus"]
    tactics = G["tactics"]
    spec, meta = AC.build_spec(task["self_deck"], task["opp_deck"],
                               task["seed"])
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    hand = [int(c) for c in meta["expected_self_opening"]] + [
        int(meta["expected_next_draw_self"])]
    deck_c, extra_c = AC.deck_counts(task["self_deck"])
    hc = Counter(hand)
    matched = []
    for t in tactics:
        if any(CM.hand_clause_ok(dict(cl), hc, deck_c, extra_c)
               for cl in (t.get("clauses") or [t])):
            matched.append(t)
    plan_win, tries = False, []
    for t in matched[:3]:
        plan = _plan_for(t["tactic_id"], t)
        if plan is None:
            continue
        r = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                                 tier="T1", max_nodes=200, time_limit=3.0,
                                 corpus=corpus)
        ok = bool(r.get("ok") and (r.get("verified") or {}).get("ok"))
        tries.append({"tactic_id": t["tactic_id"], "status": r.get("status"),
                      "ok": ok})
        if ok:
            plan_win = True
            break
    search_win, search_status, new_tactic = False, None, None
    if not plan_win:
        sr = run_search(spec, prefix=root, player=1, algo="H1", budget=120,
                        time_limit=2.0, information_mode="public_info",
                        verify=True, corpus=corpus)
        rep = sr.get("independent_replay") or {}
        search_win = bool(sr.get("found") and rep.get("ok") and
                          (rep.get("win") or {}).get("status") == "WIN_SELF")
        search_status = sr.get("status")
        if search_win and task.get("extract") and not matched:
            new_tactic = _extract(spec, meta, list(sr.get("route") or []),
                                  len(root), task, corpus)
    return {"profile": task["profile"], "variant": task["variant"],
            "seed": task["seed"], "hand": hand,
            "matched": bool(matched),
            "matched_tactics": [t["tactic_id"] for t in matched],
            "plan_win": plan_win, "plan_tries": tries,
            "search_win": search_win, "search_status": search_status,
            "new_tactic": new_tactic,
            "elapsed_sec": round(time.perf_counter() - t0, 3)}
