"""R25.6 audit part B-1: copy-count tables and slot usage."""
from collections import Counter

from experiments.circular_v2.r253 import tactic as T
from experiments.circular_v2.r256 import paths as P256

from . import audit_helpers as AH


def exp_copy_counts():
    pool, sem, tactics, rules = AH.load_small()
    groups = {"target": AH.target_ids(tactics)}
    rr, main, extra = AH.counts_from_run("exp_A_target_laplace")
    out = {"groups": {"target": len(groups["target"])}}
    for cid, tag in ((14025912, "equation"), (52354896, "joubu")):
        rows = []
        for n in (0, 1, 2, 3):
            m = Counter(main)
            d = n - m.get(cid, 0)
            m[cid] = n
            m[14558127] = m.get(14558127, 0) - d
            if m[14558127] <= 0:
                m.pop(14558127, None)
            r, v = AH.eval_counts(m, extra, tactics, sem, groups)
            rows.append({"copies": n, "vec": AH.vec_brief(v)})
        for i in range(1, len(rows)):
            rows[i]["delta_from_prev"] = {
                k: round(rows[i]["vec"][k] - rows[i - 1]["vec"][k], 6)
                for k in ("target", "startup", "handtrap", "routes")}
        out[tag] = {"cid": cid, "name": P256.name(cid), "rows": rows}
    slot_uses = {}
    for t in tactics:
        for z in ("H", "D"):
            for s in t.get(z) or ():
                if T.slot_matches(s, 52354896):
                    slot_uses.setdefault(t["id"], []).append(z + ":" + str(s.get("k")))
    out["joubu_slot_matches"] = slot_uses
    eq_use = [t["id"] for t in tactics if any(
        s.get("k") == "named" and int(s.get("cid") or 0) == 14025912
        for s in (t.get("D") or ()))]
    out["equation_named_D_tactics"] = eq_use
    return out
