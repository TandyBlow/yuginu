"""Tactic extraction from traces and deduplicated tactic database."""
import time
from collections import defaultdict

from . import card_meta as CM
from . import extract_ops as EO
from . import flow_build as FB
from . import preconditions as PC
from . import resources as RS
from .paths import sha_obj


def _op_sig(op):
    role = op.get("role") or {}
    return {
        "prompt": op.get("prompt"), "type": op.get("type"),
        "code": op.get("code"), "desc": op.get("desc"),
        "codes": sorted(op.get("codes") or []),
        "value": op.get("value"), "loc": op.get("loc"),
        "role": {k: role.get(k) for k in
                 ("location", "zone", "patterns", "count", "at_least",
                  "material_rule")} if role else None,
    }


def _req_sig(r):
    k = r.get("kind")
    if k == "card":
        return (k, r.get("code"), r.get("zone"), r.get("count"),
                bool(r.get("consume")))
    if k == "generic_card":
        return (k, r.get("zone"), tuple(r.get("patterns") or []),
                r.get("count"), bool(r.get("consume")),
                (r.get("material_rule") or {}).get("kind"))
    if k in ("deck_card",):
        return (k, r.get("code"), r.get("count"), bool(r.get("consume")))
    if k in ("deck_count", "normal_summon"):
        return (k, r.get("count"), bool(r.get("consume")))
    if k == "lp":
        return (k, r.get("amount"))
    if k == "effect_use":
        return (k, r.get("key"))
    return (k, str(r.get("value")))


def _out_sig(o):
    k = o.get("kind")
    if k == "card":
        return (k, o.get("code"), o.get("zone"), o.get("count"),
                o.get("source_zone"))
    if k == "card_state":
        return (k, o.get("code"), o.get("zone"), tuple(o.get("after") or []))
    if k == "damage":
        return (k, o.get("amount"))
    if k == "lp_gain":
        return (k, o.get("amount"))
    return (k, str(o.get("opponent_lp")))


def _restr_sig(r):
    return tuple(sorted((k, str(r.get(k))) for k in
                        ("kind", "value", "engine_code", "source", "scope")
                        if r.get(k) is not None))


def tactic_signature(ops, factors):
    A = factors["A"]
    return sha_obj({
        "ops": [_op_sig(o) for o in ops],
        "P": sorted(_req_sig(r) for r in factors["P"]),
        "C": sorted(_req_sig(r) for r in factors["C"]),
        "O": sorted(_out_sig(o) for o in factors["O"]),
        "R": sorted(_restr_sig(r) for r in factors["R"]),
        "effect_uses": sorted(set(a.get("hopt_key") or
                                  f"{a.get('code')}:{a.get('desc')}"
                                  for a in A.get("activations") or []
                                  if a.get("type") in ("activate",
                                                       "chain"))),
    })


def classify_stage(ops, factors, a):
    st = set()
    for o in ops:
        t = o.get("type")
        code = o.get("code")
        feat = RS.feature(code) if code else {}
        if t in ("activate", "chain") and feat.get("search"):
            st.add("search_effect")
        if t in ("activate", "chain") and feat.get("negate"):
            st.add("interaction")
        if t == "spsummon":
            cards = o.get("cards") or []
            if cards and cards[0].get("location") == 64:
                st.add("extra_deck_summon")
            else:
                st.add("special_summon")
        if t in ("summon", "mset"):
            st.add("normal_summon")
    if any(r.get("kind") == "deck_card" for r in factors["C"]):
        st.add("deck_to_resource")
    if any(o.get("kind") == "damage" for o in factors["O"]):
        st.add("damage")
    if factors["R"]:
        st.add("restriction")
    if any(o.get("zone") == "grave" and o.get("kind") == "card"
           for o in factors["O"]):
        st.add("grave_setup")
    if any(o.get("zone") in ("mzone", "szone") and o.get("kind") == "card"
           for o in factors["O"]):
        st.add("body_on_field")
    if a == -1:
        st.add("from_opening")
    if len(ops) == 1:
        st.add("single_decision")
    if len(ops) > 1:
        st.add("multi_effect")
    return sorted(st)


def build_tactic(trace, a, b, viewer, seed, mode, win, terminal,
                 traj_idx, source_tag=None):
    ops_raw = EO.ops_from_window(trace, a, b, viewer)
    if not ops_raw:
        return None, "no_ops"
    factors = FB.build_factors(trace, a, b, viewer, ops_raw)
    if not factors["O"] and not factors["R"] and not factors["C"]:
        return None, "no_change"
    pseen = {(r.get("kind"), r.get("zone"),
              tuple(r.get("patterns") or []), r.get("count"))
             for r in factors["P"] + factors["C"]}
    for op in ops_raw:
        for r in PC.conditions_for_op(op):
            key = (r.get("kind"), r.get("zone"),
                   tuple(r.get("patterns") or []), r.get("count"))
            if key in pseen:
                continue
            pseen.add(key)
            r["var"] = f"pc{len(pseen)}"
            factors["P"].append(r)
    ops = []
    for o in ops_raw:
        oc = {k: v for k, v in o.items() if k not in ("step_i",)}
        oc["orig_step"] = o.get("step_i")
        ops.append(oc)
    sig = tactic_signature(ops, factors)
    stage = classify_stage(ops_raw, factors, a)
    first_prompt = ops_raw[0].get("prompt") if ops_raw else None
    context_start = first_prompt or "unknown"
    root_safe = first_prompt == "SELECT_IDLECMD"
    src = {
        "seed": seed, "mode": mode, "trajectory": traj_idx,
        "win": bool(win), "terminal": terminal,
        "boundary_start": a, "boundary_end": b,
        "rooted": a == -1, "source_tag": source_tag or
        f"{mode}:{seed}:{traj_idx}",
    }
    tac = {
        "id": "t_" + sig[:12], "sig": sig,
        "ops": ops, "P": factors["P"], "C": factors["C"],
        "O": factors["O"], "R": factors["R"], "B": factors["B"],
        "A": factors["A"], "stage": stage,
        "context_start": context_start, "root_safe": root_safe,
        "source": src,
        "support": [{"tag": src["source_tag"], "seed": seed,
                     "win": bool(win), "mode": mode}],
        "n_sources": 1, "n_win_sources": 1 if win else 0,
        "n_fail_sources": 0 if win else 1,
        "verification": {"engine_instance": True, "source_win": bool(win),
                         "standalone": None, "removal": None},
    }
    return tac, None


def extract_trace(trace, seed, mode, win, terminal, traj_idx, viewer=1,
                  max_tactics=120):
    t0 = time.perf_counter()
    wins, binfo = EO.window_indices(trace, viewer)
    diags = {"n_windows": len(wins), "n_boundaries": binfo["n_boundaries"],
             "battle_cut": binfo["battle_cut"], "no_ops": 0,
             "no_change": 0, "built": 0, "unique": 0}
    by_sig, order = {}, []
    for a, b in wins:
        if len(order) >= max_tactics:
            break
        tac, why = build_tactic(trace, a, b, viewer, seed, mode, win,
                                terminal, traj_idx)
        if tac is None:
            diags[why] = diags.get(why, 0) + 1
            continue
        diags["built"] += 1
        if tac["sig"] in by_sig:
            by_sig[tac["sig"]]["windows"] = by_sig[tac["sig"]].get(
                "windows", []) + [[a, b]]
            continue
        tac["windows"] = [[a, b]]
        by_sig[tac["sig"]] = tac
        order.append(tac["sig"])
    diags["unique"] = len(order)
    diags["elapsed"] = round(time.perf_counter() - t0, 4)
    return [by_sig[s] for s in order], diags


def merge_into(db, tactics):
    """Merge extracted tactics into a tactic database dict."""
    index = {t["sig"]: i for i, t in enumerate(db.get("tactics") or [])}
    added = 0
    for t in tactics:
        if t["sig"] in index:
            cur = db["tactics"][index[t["sig"]]]
            tags = {s.get("tag") for s in cur.get("support") or []}
            for s in t.get("support") or []:
                if s.get("tag") not in tags:
                    cur["support"].append(s)
                    tags.add(s.get("tag"))
                    cur["n_sources"] += 1
                    cur["n_win_sources"] += 1 if s.get("win") else 0
                    cur["n_fail_sources"] += 0 if s.get("win") else 1
            cur["windows"] = (cur.get("windows") or []) + \
                (t.get("windows") or [])
        else:
            db.setdefault("tactics", []).append(t)
            index[t["sig"]] = len(db["tactics"]) - 1
            added += 1
    return added


def db_stats(tactics):
    n = len(tactics)
    src_tags = set()
    win_tags, fail_tags = set(), set()
    for t in tactics:
        for s in t.get("support") or []:
            src_tags.add(s.get("tag"))
            (win_tags if s.get("win") else fail_tags).add(s.get("tag"))
    n_ops = [len(t.get("ops") or []) for t in tactics]
    n_p = [len(t.get("P") or []) for t in tactics]
    n_c = [len(t.get("C") or []) for t in tactics]
    n_o = [len(t.get("O") or []) for t in tactics]
    n_r = [len(t.get("R") or []) for t in tactics]
    return {
        "n_tactics": n, "n_source_trajectories": len(src_tags),
        "n_win_source_trajectories": len(win_tags),
        "n_fail_source_trajectories": len(fail_tags),
        "n_multi_source": sum(1 for t in tactics
                              if t.get("n_sources", 1) > 1),
        "n_with_restrictions": sum(1 for t in tactics if t.get("R")),
        "n_with_generic_requirement": sum(
            1 for t in tactics if any(
                r.get("kind") == "generic_card" for r in
                (t.get("P") or []) + (t.get("C") or []))),
        "avg_ops": round(sum(n_ops) / n, 3) if n else 0,
        "avg_P": round(sum(n_p) / n, 3) if n else 0,
        "avg_C": round(sum(n_c) / n, 3) if n else 0,
        "avg_O": round(sum(n_o) / n, 3) if n else 0,
        "avg_R": round(sum(n_r) / n, 3) if n else 0,
        "max_ops": max(n_ops) if n_ops else 0,
        "stage_counts": dict(sorted(CounterStage(tactics).items())),
    }


def CounterStage(tactics):
    c = defaultdict(int)
    for t in tactics:
        for s in t.get("stage") or []:
            c[s] += 1
    return c
