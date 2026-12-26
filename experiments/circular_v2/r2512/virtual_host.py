"""P3 virtual-host sweeps and non-dominated vector analysis."""
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import virtual_model as VM

HIGHLIGHT = VM.HIGHLIGHT

ENVS = {
    "base_normal_host_3": {"N": 3, "I": 3, "extra_cap": 3},
    "no_host_light_fiend": {"I": 3, "extra_cap": 3},
    "many_light_fiend_6": {"N": 6, "I": 3, "extra_cap": 3},
    "self_special_host_3": {"S": 3, "I": 3, "extra_cap": 3},
    "stay_host_3": {"L": 3, "I": 3, "extra_cap": 3},
    "grave_host_3": {"G": 3, "I": 3, "extra_cap": 3},
    "discard_beneficiary_3": {"Ddisc": 3, "I": 3, "extra_cap": 3},
}


def _row(vec_key):
    return tuple(int(ch) for ch in vec_key)


def _eval_rows(vectors, cfg):
    out = []
    for v in vectors:
        r = VM.evaluate_vector(v, cfg)
        if r:
            out.append(r)
    return out


def env_analysis():
    out = {}
    for name, cfg in ENVS.items():
        rows = _eval_rows(VM.all_vectors(), cfg)
        front = VM.pareto_front(rows)
        by_vec = {r["vector"]: VM.objective_summary(r) for r in rows}
        out[name] = {
            "cfg": cfg,
            "pareto": [VM.objective_summary(r) for r in front],
            "pareto_vectors": [r["vector"] for r in front],
            "highlight": {k: by_vec.get(k) for k in HIGHLIGHT},
            "n_vectors": len(rows),
        }
    return out


def experiments():
    out = {}
    hv = [_row(x) for x in HIGHLIGHT]

    def sweep(name, cfgs, vectors=hv):
        rows = []
        for label, cfg in cfgs:
            by_vec = {}
            for v in vectors:
                r = VM.evaluate_vector(v, cfg)
                if r:
                    by_vec[r["vector"]] = VM.objective_summary(r)
            rows.append({"label": label, "cfg": cfg, "by_vector": by_vec})
        out[name] = rows

    sweep("A_light_fiend_count",
          [("N=%d" % k, {"N": k, "I": 3, "extra_cap": 3})
           for k in range(0, 21)])
    sweep("B_normal_vs_special_mix",
          [("N=%d,S=%d" % (k, 6 - k),
            {"N": k, "S": 6 - k, "I": 3, "extra_cap": 3})
           for k in range(0, 7)])
    sweep("C_stay_share",
          [("L=%d,N=%d" % (k, 6 - k),
            {"L": k, "N": 6 - k, "I": 3, "extra_cap": 3})
           for k in range(0, 7)])
    sweep("D_normal_already_spent",
          [("p=%s" % p, {"N": 3, "I": 3, "extra_cap": 3,
                         "normal_spent": p})
           for p in (0.0, 0.25, 0.5, 0.75, 1.0)])
    sweep("E_plain_bodies",
          [("B=%d" % k, {"N": 0, "B": k, "I": 3, "extra_cap": 3})
           for k in range(0, 11)])
    sweep("F_discard_beneficiary",
          [("D=%d" % k, {"N": 0, "Ddisc": k, "I": 3, "extra_cap": 3})
           for k in range(0, 7)])
    sweep("G_disruption_count",
          [("I=%d" % k, {"N": 3, "I": k, "extra_cap": 3})
           for k in range(0, 11)])
    sweep("H_extra_capacity",
          [("cap=%d" % k, {"N": 3, "I": 3, "extra_cap": k})
           for k in range(0, 7)])
    inter = []
    for n in (0, 2, 4, 8, 12):
        for i in (0, 2, 4, 8):
            cfg = {"N": n, "I": i, "extra_cap": 3}
            by = {}
            for v in (_row("1100"), _row("1110"), _row("1111"),
                      _row("3311")):
                r = VM.evaluate_vector(v, cfg)
                if r:
                    by[r["vector"]] = VM.objective_summary(r)
            inter.append({"label": "N=%d,I=%d" % (n, i), "cfg": cfg,
                          "by_vector": by})
    out["I_interaction_N_x_I"] = inter
    inter2 = []
    for cap in (1, 2, 3, 4):
        for s in (0, 2, 4):
            cfg = {"N": 6 - s, "S": s, "I": 3, "extra_cap": cap}
            r = VM.evaluate_vector(_row("1111"), cfg)
            inter2.append({"label": "N=%d,S=%d,cap=%d" % (6 - s, s, cap),
                           "cfg": cfg, "v1111": VM.objective_summary(r)})
    out["I_interaction_mix_x_capacity"] = inter2
    return out


def extra_analysis():
    """All 256 vectors with extra capacity 1/2/3: status and non-dom sets."""
    out = {}
    for cap in (1, 2, 3):
        cfg = {"N": 3, "I": 3, "extra_cap": cap}
        rows = _eval_rows(VM.all_vectors(), cfg)
        out["cap_%d" % cap] = {
            "n": len(rows),
            "max_any": max(r["any"] for r in rows),
            "max_joint": max(r["joint"] for r in rows),
            "pareto_vectors": [r["vector"] for r in VM.pareto_front(rows)],
        }
    return out


def run():
    P.utf8_stdio()
    P.ensure()
    doc = {"envs": env_analysis(), "experiments": experiments(),
           "extra_capacity": extra_analysis()}
    P.write_json("virtual_host.json", doc)
    return doc


if __name__ == "__main__":
    run()
