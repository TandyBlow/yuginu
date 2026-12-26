"""CLI: solve_host evaluator for Musket host + Fiendsmith vectors."""
import argparse

from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT
from experiments.circular_v2.r2512 import virtual_model as VM


def solve_host(vector="1111", extra_cap=3, n_host=14, handtraps=3):
    v = tuple(int(ch) for ch in vector)
    cfg = {"N": int(n_host), "I": int(handtraps),
           "extra_cap": int(extra_cap)}
    prof = VM.evaluate_vector(v, cfg)
    deck = RT.vector_deck(v, fill=RT.fillers("A"), extra_variant="loose")
    return {
        "vector": vector, "proxy_cfg": cfg,
        "profile": VM.objective_summary(prof),
        "component_legal_hands": [K.vec_key(h) for h in RT.legal_hands(v)],
        "deck_main_size": len(deck["main"]),
        "extra_size": len(deck["extra"]),
        "note": "proxy rule model; real-card engine evidence lives in "
                "NECROQUIP_ENGINE_VALIDATION.md and MAGICAL_MUSKET_HOST.md",
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--vector", default="1111")
    ap.add_argument("--extra-cap", type=int, default=3)
    ap.add_argument("--n-host", type=int, default=14)
    ap.add_argument("--handtraps", type=int, default=3)
    ap.add_argument("--all256", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    out = {"requests": []}
    if args.all256:
        for v in VM.all_vectors():
            out["requests"].append(solve_host("".join(map(str, v)),
                                              args.extra_cap, args.n_host,
                                              args.handtraps))
    else:
        out["requests"].append(solve_host(args.vector, args.extra_cap,
                                          args.n_host, args.handtraps))
    P.write_json("solve_host.json", out)
    print("solve_host done:", len(out["requests"]), "vectors")
    return out


if __name__ == "__main__":
    main()
