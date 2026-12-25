"""CLI: incremental slot cost and starting probability of a tactic on a host."""
import argparse
import json
import sys
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from . import incremental as INC, output as OUT, paths as P, probability as PRB


def _tactics_from(raw):
    if isinstance(raw, list):
        out = []
        for x in raw:
            out.extend(_tactics_from(x))
        return out
    if not isinstance(raw, dict):
        return []
    if raw.get("schema") == "r255_tactic_v1":
        return [raw]
    if raw.get("tactic"):
        return [raw["tactic"]]
    if isinstance(raw.get("tactics"), list):
        return [t for t in raw["tactics"] if isinstance(t, dict)]
    if isinstance(raw.get("results"), list):
        out = []
        for r in raw["results"]:
            if isinstance(r, dict) and r.get("tactic"):
                out.append(r["tactic"])
        return out
    if isinstance(raw.get("verified_tactics"), list):
        return [t.get("tactic") for t in raw["verified_tactics"]
                if isinstance(t, dict) and t.get("tactic")]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.5 tactic marginal value on host")
    ap.add_argument("--deck", required=True, help="host deck .ydk")
    ap.add_argument("--tactic", required=True, help="tactic/export JSON")
    ap.add_argument("--export", help="write result JSON")
    args = ap.parse_args(argv)
    host = P.read_ydk(P.Path(args.deck))
    raw = P.read_json(P.Path(args.tactic))
    tactics = _tactics_from(raw)
    if not tactics:
        raise SystemExit("no tactic record found in %s" % args.tactic)
    main_c = Counter(int(x) for x in host.get("main") or ())
    extra_c = Counter(int(x) for x in host.get("extra") or ())
    out_rows = []
    for i, tac in enumerate(tactics):
        meta = tac.get("meta") or {}
        req_main = meta.get("required_main") or {}
        req_extra = meta.get("required_extra") or {}
        hand_req = [int(h.get("cid")) for h in tac.get("H") or ()
                    if h.get("cid") is not None]
        inc = INC.incremental(host, req_main, req_extra)
        rm = INC.add_remove_plan(host, req_main, req_extra)
        cov_host = PRB.prob_tactic(main_c, req_main, hand_req, req_extra,
                                   extra_c)
        rm_main = {str(x["cid"]): int(x["count"])
                   for x in rm.get("suggested_remove") or ()}
        add_main = inc.get("added_main") or {}
        add_extra = inc.get("added_extra") or {}
        added = INC.mutate_host(host, add_main=add_main, remove_main=rm_main,
                                add_extra=add_extra)
        if not added.get("ok"):
            added = INC.mutate_host(host, add_main=add_main,
                                    add_extra=add_extra)
        deck_after = added["deck"]
        cov = PRB.prob_tactic(Counter(deck_after["main"]), req_main, hand_req,
                              req_extra, Counter(deck_after["extra"]))
        row = {"index": i, "id": tac.get("id"),
               "cards": [int(c) for c in tac.get("cards") or ()],
               "incremental": inc, "remove_plan": rm,
               "start_probability": cov,
               "start_probability_host_current": cov_host,
               "hand_req": hand_req}
        out_rows.append(row)
        print("=" * 72)
        print("策略 %d：%s" % (i + 1, OUT.cards_zh(row["cards"])))
        print("起手需求：%s" % (OUT.cards_zh(hand_req) or "无"))
        print("增量主卡槽：%d %s" % (
            inc["c_main"], {P.name(int(k)): v
                            for k, v in inc["added_main"].items()}))
        print("增量额外槽：%d %s" % (
            inc["c_extra"], {P.name(int(k)): v
                             for k, v in inc["added_extra"].items()}))
        print("宿主已有共享槽：%s" % (
            {P.name(int(k)): v for k, v in inc["shared_main"].items()} |
            {P.name(int(k)): v for k, v in inc["shared_extra"].items()}))
        print("需要移出卡位数：%d，建议移出：%s" % (
            rm["remove_needed"],
            [(P.name(x["cid"]), x["count"])
             for x in rm["suggested_remove"]]))
        print("起手发动概率：%.6f（%s/%s）" % (
            cov["probability"], cov["numerator"], cov["denominator"]))
        plan = meta.get("plan")
        if plan:
            print("合法步骤：")
            for line in OUT.plan_lines(plan):
                print("  " + line)
    if args.export:
        P.write_json(P.Path(args.export).resolve(), {
            "schema": "r255_marginal_out_v1", "deck": args.deck,
            "rows": out_rows})
        print("JSON 已导出：%s" % args.export)
    return 0


if __name__ == "__main__":
    sys.exit(main())
