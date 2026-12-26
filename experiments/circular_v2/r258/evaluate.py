"""CLI: evaluate a deck against real-engine environment probes."""
import argparse
import json
from collections import Counter

from experiments.circular_v2.r258 import cache as CA, deck_eval as DE
from experiments.circular_v2.r258 import env_probe as EP, env_table as ET
from experiments.circular_v2.r258 import paths as P


def _load_tactics():
    p = P.OUT / "tactics" / "r258_pool.json"
    if p.exists():
        db = P.read_json(p)
        return db.get("tactics") or []
    return None


def _envs(arg):
    return [e.strip() for e in str(arg).split(",") if e.strip()]


def evaluate_deck_file(deck_path, envs=("yaosheng",), samples=100,
                       force_probe=False, include_r256=True):
    deck = P.read_ydk(deck_path)
    main_c = Counter(deck["main"])
    extra_c = Counter(deck["extra"])
    for env in envs:
        EP.probe_env(env, n_natural=samples, force=force_probe)
    table = ET.build_table(envs)
    tactics = _load_tactics() if include_r256 else None
    res = DE.eval_deck(main_c, extra_c, envs=envs, table=table,
                       tactics=tactics, include_r256=include_r256)
    res["deck_path"] = str(deck_path)
    res["deck_sha256"] = CA.file_sha(deck_path) \
        if hasattr(CA, "file_sha") else None
    res["opponents"] = list(envs)
    res["requested_samples"] = int(samples)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.8 deck env evaluator")
    ap.add_argument("--deck", required=True)
    ap.add_argument("--opponent", default="yaosheng")
    ap.add_argument("--samples", type=int, default=100)
    ap.add_argument("--force-probe", action="store_true")
    ap.add_argument("--no-r256", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    envs = _envs(args.opponent)
    res = evaluate_deck_file(args.deck, envs=envs, samples=args.samples,
                             force_probe=args.force_probe,
                             include_r256=not args.no_r256)
    name = P.Path(args.deck).stem
    out = args.out or str(P.OUT / "evals" /
                          ("%s_%s.json" % (name, "_".join(envs))))
    P.write_json(out, res)
    brief = {
        "deck": args.deck, "opponents": envs, "out": out,
        "main_size": res["main_size"], "extra_size": res["extra_size"],
        "envs": {e: {
            "P_have_any_handtrap": res["envs"][e]["P_have_any_handtrap"],
            "P_legal_any_measured": res["envs"][e]["P_legal_any_measured"],
            "P_impact_any_measured": res["envs"][e]["P_impact_any_measured"],
            "legal_cards": res["envs"][e]["legal_cards"],
            "impact_cards": res["envs"][e]["impact_cards"],
        } for e in envs},
        "summary": res["summary"],
        "r256_startup": ((res.get("r256") or {}).get("A") or {}).get(
            "prob_any_startup"),
    }
    print(json.dumps(brief, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
