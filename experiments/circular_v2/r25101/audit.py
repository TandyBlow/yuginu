"""CLI: P1 Lurrie failure audit (24 stages + A-J contrasts)."""
from experiments.circular_v2.r25101 import audit_contrasts as AC
from experiments.circular_v2.r25101 import audit_native as AN
from experiments.circular_v2.r25101 import audit_stages as AS
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import paths as P


def run(pool, quick=True):
    FP.unpatch_formal()
    r10 = AN._r2510_one_step(pool)
    native = AN.native_numbers(pool)
    probe = AN._lurrie_probe(pool)
    con = AC.contrasts(pool, quick=quick)
    FP.patch_formal()
    f1 = AN.formal_first_layer(pool)
    st = AS.stages_24(native, r10, f1, probe)
    i_dir = con.get("I_engine_direct") or {}
    if i_dir.get("route_id"):
        for s in st["stages"]:
            if s["id"] == "23_endpoint":
                s["evidence"] = "%s engine ok (%s)" % (
                    i_dir["route_id"], i_dir.get("status"))
    ident = AN.db_identity()
    return {"db_identity": ident, "stages": st["stages"],
            "numbers": st["numbers"], "contrasts": con,
            "first_divergence": "07_useful_score / 08_search_cap / "
                                "11_apply_cap16",
            "additional_bugs": [
                "search.py duplicate make_state definition",
                "extra_link/extra_rules circular import on direct import",
                "apply_moves results[:16] truncates 61 search branches",
                "hardcoded discard choices[:6] cap",
            ]}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=98567237)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    from experiments.circular_v2.r2510 import pool as PL
    pool = PL.load_pool("all")
    res = run(pool, quick=args.quick)
    P.write_json("audit_%d.json" % args.target, res)
    print("stages=%d first_divergence=%s" % (
        len(res["stages"]), res["first_divergence"]))
    for s in res["stages"]:
        if s["status"] == "FAIL":
            print(" FAIL", s["id"], s["name"], "|", s["evidence"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
