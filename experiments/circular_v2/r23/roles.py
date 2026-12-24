"""Dynamic multi-role classification for a card in a deck context."""
from . import effect_parse as EP
from . import role_contexts as RC
from . import role_scan as RS
from .roles_blocks import (extender_roles, finalize_result, overall_status,
                           starter_roles, static_roles)
from .roles_helpers import _ROLE_ORDER, _add, _partner_candidates, _status


def analyze_card(cid, deck_name="", deck=None, depth=5, budget=350,
                 choice_cap=4, include_s6=False):
    cid = int(cid)
    if deck is None:
        from . import decks as D
        deck = D.load_deck(deck_name)
    cs = EP.card_semantics(cid)
    ident = cs["identity"]
    flags = ident["flags"]
    static = RS.scan_card(cid, deck, cs)
    sem = static["semantic_status"]
    roles, contexts, counter = {}, {}, []
    trunc_any = [False]

    def run_ctx(name, partner=None, stop=True):
        res = RC.run(name, cid, deck, depth=depth, budget=budget,
                     choice_cap=choice_cap, partner=partner)
        summ = RC.summarize(res, cid)
        key = name if partner is None else "%s+%s" % (name, partner)
        contexts[key] = summ
        if summ["budget_exhausted"] or summ["depth_exhausted"]:
            trunc_any[0] = True
        if not summ["effective"]:
            counter.append({"context": key, "result": "no_effective_path",
                            "truncated": summ["truncated"],
                            "nodes": summ["nodes"]})
        return res, summ

    r0, s0 = run_ctx("S0_lone")
    r1, s1 = run_ctx("S1_filler")
    r2, s2 = run_ctx("S2_field_body")
    base_s, base_r = RC.baseline_s2(cid, deck, depth=depth, budget=budget,
                                    choice_cap=choice_cap)
    contexts["baseline_S2_body_only"] = base_s
    if RC.has_grave_effect(cs):
        run_ctx("S4_grave_self")
    if RC.needs_grave_context(cs):
        run_ctx("S3_grave_body")
    if flags.get("trap") or (static["gy_active"]) or \
            (flags.get("monster") and any(e.get("active") and
                                          "mzone" in (e.get("zones") or [])
                                          for e in cs.get("effects") or [])):
        run_ctx("S5_trap_set")
    if "从额外卡组特殊召唤的怪兽" in (ident.get("desc") or ""):
        run_ctx("S_extra_field")
    if include_s6:
        run_ctx("S6_five_hand")
    if s0["effective"]:
        run_ctx("S_extra_removed")

    v0, v2 = RC.vec_resource(r0), RC.vec_resource(r2)
    vbase = RC.vec_resource(base_r)
    prov_base = [{"source": "r12:index_v2" if cs.get("indexed") else "none",
                  "v2_path": "script/c%d.lua" % cid,
                  "materials": bool(cs.get("materials"))}]
    starter_roles(roles, static, sem, cid, deck, flags, prov_base, run_ctx,
                  contexts, counter, s0, s1, cs)
    extender_roles(roles, static, sem, cid, contexts, base_s, v0, v2,
                   vbase, s0, s2, prov_base)
    static_roles(roles, static, sem, ident, contexts, prov_base)
    overall = overall_status(roles, trunc_any, sem, static)
    return finalize_result(cid, deck_name, ident, cs, roles, contexts,
                           counter, static, sem, overall, trunc_any)
