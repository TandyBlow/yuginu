"""Starter role builder for R23 analyze_card."""
from . import identity as ID
from .roles_helpers import _add, _partner_candidates, _status


def starter_roles(roles, static, sem, cid, deck, flags, prov_base, run_ctx,
                  contexts, counter, s0, s1, cs):
    if s0["effective"]:
        first = (s0["trace"] or [{}])[0]
        feff = None
        if first.get("cid") == cid and first.get("eid"):
            feff = next((e for e in cs.get("effects") or ()
                         if e.get("eid") == first["eid"]), None)
        fkinds = set()
        if feff:
            fkinds = {s.get("kind") for s in feff.get("supplies") or ()}
        indirect = bool(feff) and fkinds and fkinds <= {"send_to_grave"}
        rname = "starter_indirect" if indirect else "starter_direct"
        conds = (["deterministic; relies on another card's GY/sent resource"]
                 if indirect else
                 ["single card in hand, empty field/GY",
                  "deterministic (no draw reliance)"])
        _add(roles, rname, _status(sem), conditions=conds,
             evidence=[{"context": "S0_lone", "trace": s0["trace"],
                        "effective": s0["evidence"],
                        "metrics": s0["metrics"]}],
             provenance=prov_base)
    elif s1["effective"]:
        generic = any(x.get("generic") for x in static["hand_cost_filters"])
        cond = ("requires one generic hand card as cost/context"
                if generic else "requires one extra hand card in context")
        _add(roles, "starter_pseudo", "conditionally_valid",
             conditions=[cond], evidence=[
                 {"context": "S1_filler", "trace": s1["trace"],
                  "effective": s1["evidence"], "metrics": s1["metrics"]},
                 {"counterexample": "S0_lone did not reach effective resource",
                  "context": "S0_lone"}],
             provenance=prov_base)
        counter.append({"context": "S0_lone->S1_filler",
                        "result": "direct_starter_refuted",
                        "cost_condition": cond})
    else:
        hfs = [x for x in static["hand_cost_filters"]
               if not x.get("generic")]
        partner_found = False
        for hf in hfs[:2]:
            for partner in _partner_candidates(cid, deck, hf["filter"],
                                               limit=2):
                rp, sp = run_ctx("S1_partner", partner=partner)
                if sp["effective"]:
                    name = ID.name(partner)
                    _add(roles, "starter_pseudo", "conditionally_valid",
                         conditions=[
                             "requires hand partner matching: " +
                             ID.describe_filter_zh(hf["filter"]),
                             "partner used: %s (%s)" % (name, partner)],
                         evidence=[{"context": "S1_partner+%s" % partner,
                                    "trace": sp["trace"],
                                    "effective": sp["evidence"],
                                    "metrics": sp["metrics"],
                                    "effect": hf.get("eid")}],
                         provenance=prov_base)
                    partner_found = True
                    break
            if partner_found:
                break
        if not partner_found and flags.get("trap") and \
                contexts.get("S5_trap_set", {}).get("effective"):
            sp = contexts["S5_trap_set"]
            _add(roles, "starter_conditional", "conditionally_valid",
                 conditions=["trap must be set for a prior turn"],
                 evidence=[{"context": "S5_trap_set", "trace": sp["trace"],
                            "effective": sp["evidence"],
                            "metrics": sp["metrics"]}],
                 provenance=prov_base)
