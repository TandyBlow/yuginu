"""R25.11.1 P0: audit what 'expand' actually means in the template model."""
import argparse
import json
import time

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r25111 import paths as P


def _probe(pool, fillers, vec, hand, label):
    from experiments.circular_v2.r25102 import hand_search as HS
    from experiments.circular_v2.r25111 import probe_lib as PL
    deck = PL.build_deck(pool, vec, fillers)
    fill = [int(c) for c in deck.get("fillers") or []]
    opts = {"inert_cids": fill, "inert_mode": "strict",
            "forbid_deck_cids": fill, "forbid_extra_cids": fill}
    t0 = time.time()
    res = HS.solve_hand(pool, deck, hand, opts=opts, max_depth=8,
                        max_expansions=150, time_limit=5.0, max_states=500,
                        route_cap=5, experiment="r25111:p0",
                        compute_capabilities="routes", return_states=True)
    states = [s for s in (res.get("_states") or []) if s.get("steps")]
    route_kinds = []
    for s in states[:10]:
        steps = s.get("steps") or []
        ops = [(x.get("op"), int(x.get("card") or 0)) for x in steps]
        if all(o == "normal_summon" for o, _ in ops):
            kind = "normal_summon_only"
        elif ops and ops[0][0] == "normal_summon" and \
                all(o == "link_summon" for o, _ in ops[1:]):
            kind = "normal_summon_then_link"
        elif any(o == "search" for o, _ in ops) or any(
                x.get("search") for x in steps):
            kind = "includes_search"
        else:
            kind = "other_action"
        if kind not in route_kinds:
            route_kinds.append(kind)
    return {
        "label": label, "vec": list(vec), "hand": hand,
        "status": res.get("status"), "n_states": len(states),
        "route_kinds": route_kinds, "seconds": round(time.time() - t0, 2)}


def _explain():
    return {
        "source_definition": (
            "r2511/routes.solve_one records every HS.solve_hand terminal state "
            "including the initial state; compile_template keeps its depth=len"
            "(steps); eval_lib sets expanded = depth>0 and conditions.feature_"
            "mask emits condition 'expand' whenever expanded is true; the "
            "CountModel treats condition 'expand' like any other mask bit."),
        "consequence": (
            "'expand' is true for any valid template with at least one "
            "recorded solver step: a bare normal_summon of an otherwise "
            "unused monster, a discard/cost-only action, a search with no "
            "follow-up, a link_summon with no usable effect, or an "
            "activation that returns to an equivalent state all satisfy it. "
            "It is not a criterion of useful development."),
        "observed_rate_reason": (
            "For every component hand multiset the solver's first action "
            "layer includes normal_summon/activation if the card is legal, "
            "so max expand over budget B tracks probability of drawing at "
            "least one component; the reported max equals 1-C(40-B,5)/C(40,5) "
            "for B=1..18 because every single component hand can perform some "
            "depth>=1 step in the universal deck (or after link/effect)."),
    }


def run(args):
    P.utf8_stdio(); P.ensure()
    from experiments.circular_v2.r25111 import probe_lib as PL
    pool, _d, fillers, _df = PL.pool()
    rows = []
    for i, cid in enumerate(K.COMPONENTS):
        vec = [0] * K.N
        vec[i] = 1
        hand = [int(cid)] + [int(c) for c in fillers[:4]]
        rows.append(_probe(pool, fillers, vec, hand, "isolated_" + K.LABELS[i]))
    out = {"explain": _explain(), "probes": rows,
           "decision": (
               "expand is downgraded to a debug/existence statistic; it must "
               "not be used as the primary objective for construction "
               "optimization. Reports from R25.11 that used expand as a "
               "proxy are reclassified accordingly.")}
    P.write_json("expand_audit.json", out)
    lines = ["# Expand 判据审计（R25.11.1 P0）", "",
             "## 定义链", "", out["explain"]["source_definition"], "",
             out["explain"]["consequence"], "",
             out["explain"]["observed_rate_reason"], "",
             "## 单卡孤立探测（牌组仅有该卡1张 + 填充卡；起手=该卡+4填充）", "",
             "| 卡 | status | 非空路线数 | 路线类型 |", "|---|---|---|---|"]
    for r in rows:
        lines.append("| %s | %s | %d | %s |" % (
            r["label"], r["status"], r["n_states"],
            ",".join(r["route_kinds"]) or "none"))
    lines += ["", "## 结论", "", out["decision"], ""]
    P.write_text("EXPAND_DEFINITION_AUDIT.md", "\n".join(lines) + "\n")
    print(json.dumps({"rows": [(r["label"], r["n_states"], r["route_kinds"])
                               for r in rows]}, ensure_ascii=False))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.parse_args(argv)
    run(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
