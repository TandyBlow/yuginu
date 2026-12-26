"""CLI: verify R25.12 artifacts, YDK decks, engine probes and route replay."""
import argparse
import json

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P


def verify_ydks():
    out = {}
    ddir = P.OUT / "decks"
    for p in sorted(ddir.glob("*.ydk")):
        main, extra, sec = [], [], None
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("!"):
                if line.startswith("#extra"):
                    sec = "extra"
                continue
            cid = int(line)
            if cid == 0:
                continue
            if sec == "extra":
                extra.append(cid)
            else:
                main.append(cid)
        counts = {}
        for c in main:
            counts[c] = counts.get(c, 0) + 1
        ok = (len(main) == 40 and len(extra) <= 15 and
              all(n <= 3 for n in counts.values()))
        out[p.name] = {"main": len(main), "extra": len(extra),
                       "max_copy": max(counts.values()) if counts else 0,
                       "ok": ok}
    return out


def verify_probes():
    out = {}
    for name in ("necroquip_probes.json", "musket_probes.json",
                 "musket_column.json"):
        d = P.read_json(name, {}) or {}
        sub = {}
        for k, v in d.items():
            if isinstance(v, dict):
                sub[k] = {"ok": bool(v.get("ok")),
                          "core_errors": v.get("core_errors") or []}
        out[name] = sub
    route = P.read_json("route_library.json", {}) or {}
    out["route_library"] = {
        "n": len(route.get("routes") or []),
        "all_engine_ok": all(r.get("engine_ok") for r in
                             route.get("routes") or []),
    }
    return out


def verify_artifacts():
    need = [
        "R25112_VALIDATION_CORRECTED.md", "NECROQUIP_ENGINE_VALIDATION.md",
        "VIRTUAL_HOST_THRESHOLD.md", "MAGICAL_MUSKET_HOST.md",
        "RESOURCE_SHARING_REPORT.md", "SLOT_COMPETITION_REPORT.md",
        "HOST_COUNT_OPTIMIZATION.md", "ENGINE_ACCEPTANCE.md",
        "MAGICAL_MUSKET_FIENDSMITH_GUIDE_ZH.md", "ROUND2512_REPORT.md",
        "p0_validation_corrected.json", "necroquip_probes.json",
        "necroquip_solver.json", "musket_probes.json",
        "musket_column.json", "host_resources.json", "virtual_host.json",
        "threshold.json", "slot_competition.json", "joint_eval.json",
        "host_count_optimization.json", "acceptance_samples.json",
        "freeze_manifest.json", "route_library.json", "disruption.json",
    ]
    rows = {}
    for n in need:
        p = P.OUT / n
        rows[n] = {"exists": p.exists(),
                   "bytes": p.stat().st_size if p.exists() else 0}
    return rows


def verify_replay_one():
    """Independently replay one cached P0 route via real ocgcore."""
    p = P.OUT / "cache" / "p0" / "strict" / "1111" / "0011.json"
    if not p.exists():
        return {"ok": False, "reason": "cache_missing"}
    d = json.loads(p.read_text(encoding="utf-8"))
    rid = next((r for r, e in (d.get("engine") or {}).items()
                if e.get("ok")), None)
    if rid is None:
        return {"ok": False, "reason": "no_verified_route"}
    from experiments.circular_v2.r25102 import engine_hand as EH
    from experiments.circular_v2.r2512 import runtime as RT
    fill = RT.fillers("A")
    deck = RT.vector_deck(K.vec_from_key("1111"), fill=fill,
                          extra_variant="loose")
    hand = RT.make_hand(K.vec_from_key("0011"), fill)
    v = EH.verify_route(deck, hand, d["routes"][rid])
    return {"ok": bool(v.get("ok")), "route_id": rid}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    doc = {"ydks": verify_ydks(), "probes": verify_probes(),
           "artifacts": verify_artifacts(),
           "replay_one": verify_replay_one() if args.full else None}
    ok = all(v.get("ok") for v in doc["ydks"].values()) and \
        all(all(x.get("ok") for x in v.values())
            for k, v in doc["probes"].items() if k != "route_library") and \
        doc["probes"]["route_library"].get("all_engine_ok") and \
        all(v.get("exists") for v in doc["artifacts"].values())
    doc["all_ok"] = bool(ok)
    P.write_json("verify_report.json", doc)
    print("verify all_ok =", ok)
    return doc


if __name__ == "__main__":
    main()
