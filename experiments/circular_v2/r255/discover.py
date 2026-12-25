"""CLI: discover legal multi-step tactics from a pool or start card."""
import argparse
import json
import sys

from . import counterfactual as CF, incremental as INC, output as OUT, paths as P
from . import planner as PL, synthesize as SY


def _load_pool(path):
    if not path:
        return []
    p = P.Path(path)
    raw = P.read_json(p)
    if isinstance(raw, list):
        out = []
        for x in raw:
            cid = int(x["cid"]) if isinstance(x, dict) and "cid" in x else int(x)
            if cid not in out:
                out.append(cid)
        return out
    if isinstance(raw, dict):
        if raw.get("cids"):
            return [int(x) for x in raw["cids"]]
        if raw.get("cards"):
            out = []
            for x in raw["cards"]:
                cid = int(x["cid"]) if isinstance(x, dict) else int(x)
                if cid not in out:
                    out.append(cid)
            return out
        if raw.get("pools"):
            k = str(max(int(x) for x in raw["pools"]))
            return [int(x["cid"]) for x in raw["pools"][k]["cards"]]
    raise SystemExit("unrecognized pool json format: %s" % path)


def _deck_host(path):
    return P.read_ydk(P.Path(path))


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.5 generic tactic discovery")
    ap.add_argument("--pool", help="pool json (list/cids/cards/r254 pools)")
    ap.add_argument("--start-card", action="append", default=[],
                    help="starting card id (repeat or comma separated)")
    ap.add_argument("--verify", action="store_true",
                    help="run real ocgcore verification")
    ap.add_argument("--counterfactual", action="store_true")
    ap.add_argument("--max-depth", type=int, default=3)
    ap.add_argument("--max-states", type=int, default=160)
    ap.add_argument("--max-plans", type=int, default=8)
    ap.add_argument("--target-cap", type=int, default=3)
    ap.add_argument("--starter-limit", type=int, default=30)
    ap.add_argument("--engine-limit", type=int, default=30)
    ap.add_argument("--host", help="host deck .ydk for incremental slots")
    ap.add_argument("--export", help="write result JSON")
    args = ap.parse_args(argv)
    starts = []
    for s in args.start_card:
        for part in str(s).split(","):
            if part.strip():
                starts.append(int(part.strip()))
    pool = _load_pool(args.pool)
    universe = []
    for c in list(starts) + list(pool):
        if int(c) not in universe:
            universe.append(int(c))
    opts = {"max_depth": args.max_depth, "max_states": args.max_states,
            "max_plans": args.max_plans, "target_cap": args.target_cap,
            "allow_support": True}
    if not universe:
        raise SystemExit("empty universe: provide --pool or --start-card")
    plans = []
    if starts:
        for st in starts:
            r = PL.plan_from_start([st], universe, opts)
            for p in r.get("plans") or ():
                plans.append(p)
    else:
        r = PL.plan_any_starter(universe, opts,
                                limit_plans=max(args.max_plans, 40))
        for p in r.get("plans") or ():
            if len(p.get("steps") or ()) >= 2:
                plans.append(p)
    host = _deck_host(args.host) if args.host else None
    seen, results = set(), []
    engine_used = 0
    for p in plans:
        key = json.dumps(p.get("steps"), sort_keys=True, ensure_ascii=False,
                         default=str)
        if key in seen:
            continue
        seen.add(key)
        if len(p.get("steps") or ()) < 2:
            continue
        if len(results) >= args.max_plans:
            break
        if args.verify and engine_used < args.engine_limit:
            engine_used += 1
            v = SY.verify_plan(p, host_deck=host)
            tac = v["tactic"]
            cf = None
            if args.counterfactual and v["ok"]:
                cf = CF.counterfactual_suite(v)
                tac["counterfactual"] = cf
            results.append({"plan": p, "level": v["level"],
                            "status": v["status"], "failure": v["failure"],
                            "tactic": tac, "counterfactual": cf,
                            "ok": v["ok"]})
        else:
            results.append({"plan": p, "level": "T3", "status": "plan",
                            "failure": None, "ok": False,
                            "tactic": {"cards": p.get("cards"),
                                       "meta": {"plan": p,
                                                "required_main": {}},
                                       "A": {"steps": p.get("steps")},
                                       "O": {"outputs": []}}})
    for i, r in enumerate(results):
        tac = dict(r["tactic"])
        tac["meta"] = dict(tac.get("meta") or {})
        if host and r["plan"]:
            tac["meta"]["host_incremental"] = INC.incremental(
                host, dict(tac["meta"].get("required_main") or {}),
                dict(tac["meta"].get("required_extra") or {}))
        print("=" * 72)
        print("#%d level=%s status=%s ok=%s" % (
            i + 1, r["level"], r["status"], r["ok"]))
        print(OUT.tactic_zh(tac))
        if r.get("counterfactual"):
            rem = r["counterfactual"].get("removal") or {}
            print("反事实确认：%s" % rem.get("confirmed"))
    if host:
        print("=" * 72)
        print("宿主卡组：%s（%d 主卡）" % (args.host, len(host.get("main") or ())))
    out = {
        "schema": "r255_discover_out_v1",
        "start_cards": starts, "universe_size": len(universe),
        "verify": bool(args.verify), "results": [
            {"level": r["level"], "status": r["status"],
             "failure": r["failure"],
             "plan": r["plan"],
             "tactic_brief": OUT.tactic_brief(
                 dict(r["tactic"], meta=dict(
                     (r["tactic"].get("meta") or {}),
                     plan=r["plan"]))),
             "tactic": r["tactic"],
             "counterfactual": r.get("counterfactual")}
            for r in results],
    }
    if args.export:
        P.write_json(P.Path(args.export).resolve(), out)
        print("JSON 已导出：%s" % args.export)
    print("共 %d 条策略，其中引擎验证通过 %d 条" % (
        len(results), sum(1 for r in results if r["ok"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
