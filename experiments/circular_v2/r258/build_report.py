"""Human-readable decklist and provenance reports for R25.8 builds."""
from collections import Counter

from experiments.circular_v2.r258 import deck_eval as DE
from experiments.circular_v2.r258 import env_table as ET, handtrap as HT, paths as P
from experiments.circular_v2.r258 import prob as PR


def decklist_text(main_c, extra_c):
    lines = ["# Main Deck (%d)" % sum(main_c.values())]
    for cid, n in sorted(main_c.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append("%d x %d %s" % (n, cid, P.card_name(cid)))
    lines.append("")
    lines.append("# Extra Deck (%d)" % sum(extra_c.values()))
    for cid, n in sorted(extra_c.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append("%d x %d %s" % (n, cid, P.card_name(cid)))
    return "\n".join(lines) + "\n"


def tactic_roles(cid, tactics):
    roles = []
    for t in tactics:
        for z in ("H", "D", "E"):
            for s in t.get(z) or ():
                src = s.get("source_cid") if s.get("source_cid") is not None \
                    else s.get("cid")
                if src is not None and int(src) == int(cid):
                    roles.append({"tactic": t.get("id"), "zone": z,
                                  "kind": s.get("k"),
                                  "category": t.get("category")})
    return roles


def starter_summary(res):
    A = (res or {}).get("A") or {}
    per = (res or {}).get("per_tactic") or []
    return {
        "startup_category_prob": A.get("startup_category") or {},
        "prob_one_card": A.get("prob_one_card"),
        "prob_pseudo_one": A.get("prob_pseudo_one"),
        "prob_two_card": A.get("prob_two_card"),
        "prob_joint_no_single": A.get("prob_joint_no_single"),
        "startup_tactics": [
            {"id": p.get("id"), "category": p.get("category"),
             "prob_covered": p.get("prob_covered"),
             "h_len": p.get("h_len"), "d_len": p.get("d_len"),
             "tags": p.get("tags")}
            for p in per if p.get("startup")],
        "extender_tactics": [
            {"id": p.get("id"), "category": p.get("category"),
             "prob_covered": p.get("prob_covered"),
             "tags": p.get("tags")}
            for p in per if not p.get("startup") and p.get("tags")],
    }


def handtrap_report(main_c, table, envs):
    rows = DE._card_rows(Counter(main_c), table, envs)
    ht = {k: v for k, v in rows.items() if v.get("handtrap_like")}
    return {
        "handtrap_cards": ht,
        "supported": [k for k, v in ht.items() if v["supported_generic"]],
        "unsupported": [k for k, v in ht.items()
                        if not v["supported_generic"]],
        "unidentified": [k for k, v in rows.items() if v["unidentified"]],
        "no_use": [k for k, v in rows.items()
                   if not v["handtrap_like"] and not v["categories"] and
                   v["unidentified"]],
        "duplicate_tradeoffs": {
            k: PR.duplicate_tradeoff(Counter(main_c), int(k))
            for k, v in ht.items()},
    }


def copy_rationale(main_c, cid):
    out = {}
    for n in (1, 2, 3):
        filler = 40 - n
        deck = {int(cid): n}
        if filler:
            deck[89631139] = filler
        out[str(n)] = {
            "P_have": PR.p_card_at_least(deck, int(cid), 1),
            "P_hold_ge2": PR.p_card_at_least(deck, int(cid), 2),
        }
    return out


def build_report(main_c, extra_c, rec, table, envs):
    counts = Counter(main_c)
    res = rec.get("result") or {}
    eval_rows = DE._card_rows(counts, table, envs) if envs else {}
    return {
        "decklist": decklist_text(counts, Counter(extra_c)),
        "main_card_rows": {
            str(c): {
                "count": n, "name": P.card_name(c),
                "tactic_roles": tactic_roles(c, rec.get("_tactics") or []),
                "capability": HT.capability(c),
                "eval": eval_rows.get(str(c)),
                "copy_rationale": copy_rationale(counts, c),
            } for c, n in sorted(counts.items())},
        "extra_card_rows": {
            str(c): {"count": n, "name": P.card_name(c),
                     "tactic_roles": tactic_roles(
                         c, rec.get("_tactics") or [])}
            for c, n in sorted(Counter(extra_c).items())},
        "starters": starter_summary(res),
        "handtraps": handtrap_report(counts, table, envs) if envs else None,
        "env_metrics": rec.get("env_metrics"),
        "generic_metrics": (rec.get("generic") or {}).get("rows")
        if rec.get("generic") else None,
        "tactic_roles_hint": "roles map tactic slots to this card",
    }
