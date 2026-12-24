"""Extract a parametric plan from a verified tactic route and trace."""
import time

from ..r16 import decks
from ..r19 import paths as P19
from ..r19 import tactic_trace as TT
from ..r19 import validate_r18_core as C
from ..r17.backend import shared_corpus_instance
from . import paths
from .plan_extract_helpers import (_compact_events, _gc_role_map,
                                   _relation_hint, _var_name)
from .plan_model import loc_name, parse_label, plan_sha

VIEWER = 1


def build_plan(tactic, corpus=None, trace=None):
    t0 = time.perf_counter()
    corpus = corpus or shared_corpus_instance()
    route = (tactic.get("plan") or {}).get("route") or []
    if trace is None:
        cases = {c["case_id"]: c for c in C.load_cases()}
        case = cases.get(tactic.get("case_id"))
        if case is None:
            return {"ok": False, "error": "case_missing"}
        spec, _meta, _prefix = C.prepare(case, corpus)
        trace = TT.trace_route(spec, route, viewer=VIEWER, corpus=corpus)
    if not trace.get("ok"):
        return {"ok": False, "error": trace.get("error") or "trace_failed"}
    steps = [s for s in trace.get("steps") or []
             if not s.get("mismatch") and s.get("player") == VIEWER]
    viewer_ops = steps
    gc_roles = _gc_role_map(tactic)
    cl = (tactic.get("clauses") or [tactic])[0]
    hm = {int(k): int(v) for k, v in (cl.get("hand_min") or {}).items()}
    ops, vars_ = [], {}
    for oi, st in enumerate(viewer_ops):
        parsed = parse_label(st.get("label"), VIEWER)
        prompt = st.get("pt")
        ev_summary, produces = _compact_events(st.get("events"))
        refs = []
        for c in parsed.get("cards") or []:
            code = c["code"]
            loc = c.get("loc")
            seq = c.get("seq")
            role = None
            if st.get("i") in gc_roles and loc == 2:
                role = {"kind": "cost_role", **gc_roles[st.get("i")]}
            ref = {"code": code, "player": c.get("player", VIEWER),
                   "location": loc, "sequence": seq, "var": _var_name(c, VIEWER),
                   "role": role, "hand_min_required": bool(hm.get(code, 0) > 0
                                                            and loc == 2)}
            refs.append(ref)
        if not refs and st.get("chosen_cards"):
            for c in st["chosen_cards"]:
                info = c.get("info") or {}
                loc = info.get("location")
                if loc is None:
                    continue
                ref = {"code": int(c.get("code", 0)),
                       "player": info.get("player"), "location": loc,
                       "sequence": info.get("sequence"),
                       "var": _var_name({"code": c.get("code"), "loc": loc},
                                        VIEWER),
                       "role": None, "hand_min_required": False}
                refs.append(ref)
        hint = _relation_hint(prompt, refs, viewer_ops, oi, st.get("events"))
        op = {
            "op_id": oi, "route_index": st.get("i"), "prompt": prompt,
            "type": parsed.get("prefix"), "label": st.get("label"),
            "actor": VIEWER, "refs": refs, "effect": parsed.get("effect"),
            "desc": parsed.get("desc"), "place": parsed.get("place"),
            "position": parsed.get("position"), "value": parsed.get("value"),
            "relation_hint": hint,
            "preconditions": {
                "turn": st.get("turn"), "phase": st.get("phase"),
                "turn_player": st.get("turn_player"),
                "turn_count": st.get("turn"),
                "chain_len": st.get("chain"),
                "restrictions": st.get("restrictions"),
                "normal_activity": st.get("normal_activity"),
                "n_legal": st.get("n_legal"),
                "requires_normal": parsed.get("prefix") == "summon",
            },
            "zone": (refs[0]["location"] if refs else
                     (parsed.get("place") or {}).get("loc")),
            "expected_events": ev_summary, "produces_codes": produces,
            "allowed_interrupt": True,
            "provenance": {"route_index": st.get("i"),
                           "prompt_hash": None,
                           "source_route_digest":
                               tactic.get("source_route_digest")},
        }
        ops.append(op)
        for r in refs:
            v = vars_.setdefault(r["var"], {
                "var": r["var"], "code": r["code"],
                "locations": set(), "first_op": oi, "roles": set()})
            v["locations"].add(r["location"])
            if r["role"]:
                v["roles"].add("cost_role")
            v["roles"].add(hint)
    for v in vars_.values():
        v["locations"] = sorted(x for x in v["locations"] if x is not None)
        v["roles"] = sorted(v["roles"])
    for oi, op in enumerate(ops):
        op["future_vars"] = sorted({r["var"] for op2 in ops[oi + 1:]
                                    for r in op2["refs"]})
        op["alt_codes"] = sorted({c for op2 in ops[oi:]
                                  for r in op2["refs"]
                                  for c in ((r.get("role") or {}).get(
                                      "eligible") or [])})
    plan = {
        "ok": True, "plan_id": "P_" + str(tactic.get("tactic_id")),
        "tactic_id": tactic.get("tactic_id"),
        "case_id": tactic.get("case_id"),
        "group": tactic.get("deck_group"),
        "self_deck": tactic.get("self_deck"),
        "viewer": VIEWER, "source_route_len": len(route),
        "route_digest": tactic.get("source_route_digest"),
        "ops": ops, "variables": sorted(vars_.values(),
                                        key=lambda v: v["first_op"]),
        "milestones": [{"op_id": o["op_id"], "produces_codes":
                        o["produces_codes"]}
                       for o in ops if o["produces_codes"]],
        "extract_sec": round(time.perf_counter() - t0, 3),
    }
    plan["plan_sha256"] = plan_sha(plan)
    return plan


def render_plan_zh(plan, max_ops=None):
    lines = []
    for op in plan.get("ops") or []:
        if max_ops and op["op_id"] >= max_ops:
            break
        parts = []
        for r in op.get("refs") or []:
            nm = decks.card_name(int(r["code"])) or str(r["code"])
            parts.append(f"{nm}({loc_name(r.get('location'))})")
        tgt = ", ".join(parts) if parts else ""
        if op.get("place"):
            tgt = f"区域 {op['place']}"
        if op.get("position"):
            tgt = f"表示形式 {op['position']}"
        lines.append(f"{op['op_id']}. [{op.get('prompt')}] {op.get('type')} "
                     f"{op.get('label')} {('=> ' + tgt) if tgt else ''}")
    return lines


def build_all_plans(tactics=None, write=True):
    tactics = tactics or P19.read_json(P19.OUT / "tactics_db_refined.json")["tactics"]
    corpus = shared_corpus_instance()
    plans, failed = [], []
    for t in tactics:
        if not t.get("ok"):
            continue
        p = build_plan(t, corpus=corpus)
        if p.get("ok"):
            plans.append(p)
        else:
            failed.append({"tactic_id": t.get("tactic_id"),
                           "error": p.get("error")})
    doc = {"n": len(plans), "failed": failed, "plans": plans}
    if write:
        paths.write_json(paths.OUT / "plans_db.json", doc)
    return doc
