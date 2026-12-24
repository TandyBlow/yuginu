"""CLI: generic single-turn lethal solver on real ocgcore states."""
import argparse
import json
import sys

from .battle_scenarios import build_cases
from .lethal import find_lethal
from .format import route_zh


def _load_state(args):
    if args.spec:
        with open(args.spec, encoding="utf-8") as fh:
            data = json.load(fh)
        if "spec" in data:
            return data
        return {"spec": data,
                "prefix": json.loads(args.prefix) if args.prefix else []}
    if args.ydk:
        from . import decks
        from .turns import prefix_to_turn
        spec, _meta = decks.build_initial_state(
            args.ydk, args.opp_ydk, seed=args.seed,
            self_player=args.player)
        prefix = []
        if args.advance_turn is not None:
            adv = prefix_to_turn(spec, player=args.player, mode=args.mode)
            if adv.get("status") != "OK":
                raise RuntimeError(f"advance_turn failed: {adv.get('status')}")
            prefix = adv.get("prefix", [])
        elif args.prefix:
            prefix = json.loads(args.prefix)
        return {"spec": spec, "prefix": prefix}
    cases = build_cases()
    name = args.scenario or "three_blue_eyes_lethal"
    if name not in cases:
        raise SystemExit(f"unknown scenario {name}; choices={sorted(cases)}")
    cfg = cases[name]
    return {"spec": cfg["spec"], "prefix": cfg.get("prefix", [])}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default=None)
    ap.add_argument("--spec", default=None)
    ap.add_argument("--ydk", default=None)
    ap.add_argument("--opp-ydk", default=None)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--player", type=int, default=None)
    ap.add_argument("--advance-turn", type=int, default=None)
    ap.add_argument("--prefix", default=None)
    ap.add_argument("--budget", "--search-budget", dest="budget", type=int,
                    default=200)
    ap.add_argument("--max-prompts", type=int, default=600)
    ap.add_argument("--max-depth", type=int, default=300)
    ap.add_argument("--opponent-policy", default="decline")
    ap.add_argument("--info", default="perfect_info",
                    choices=["perfect_info", "public_info"])
    ap.add_argument("--mode", default="v2", choices=["v2", "lua"])
    ap.add_argument("--strict-scripts", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    state = _load_state(args)
    res = find_lethal(
        state, player=args.player, search_budget=args.budget,
        opponent_policy=args.opponent_policy,
        information_mode=args.info, mode=args.mode,
        max_prompts=args.max_prompts, max_depth=args.max_depth,
        strict_scripts=args.strict_scripts)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if res.get("route"):
        res["route_zh"] = route_zh(res["route"], res.get("player"))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({
        "status": res["status"], "lethal": res.get("lethal"),
        "search": res.get("search"),
        "conditions": {k: res.get("conditions", {}).get(k)
                       for k in ("opponent_mode", "opponent_policy",
                                 "information_mode", "exhaustive",
                                 "completeness_basis", "unsupported",
                                 "error")},
        "replay_ok": (res.get("replay_check") or {}).get("ok"),
        "route_len": len(res.get("route") or []),
        "route_zh": res.get("route_zh"),
    }, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
