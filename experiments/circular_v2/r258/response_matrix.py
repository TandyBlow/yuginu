"""Export handtrap x environment response matrix from env_table.json."""
from experiments.circular_v2.r258 import cardinfo as CI, handtrap as HT
from experiments.circular_v2.r258 import env_table as ET, paths as P

FIELDS = ("P_legal_route", "windows_per_route", "activation_success_rate",
          "resolve_rate", "impact_rate", "interrupt_rate",
          "same_endboard_rate", "zero_benefit_rate", "draw_total",
          "branch_samples", "n_route_samples")


def build_matrix(envs=("yaosheng", "zhanji")):
    table = ET.build_table(envs)
    cids = set()
    for env in envs:
        cids |= set((((table.get("envs") or {}).get(env) or {}).get(
            "cards") or {}).keys())
    rows = []
    for cid_s in sorted(cids, key=lambda s: int(s)):
        cid = int(cid_s)
        cap = HT.capability(cid)
        row = {"cid": cid, "name": CI.name(cid),
               "categories": list(cap.get("categories") or ()),
               "interference_effect": cap.get("interference_effect"),
               "indirect_interference": cap.get("indirect_interference"),
               "handtrap_like": cap.get("handtrap_like"), "envs": {}}
        for env in envs:
            r = (((table.get("envs") or {}).get(env) or {}).get(
                "cards") or {}).get(cid_s) or {}
            row["envs"][env] = {k: r.get(k) for k in FIELDS}
        rows.append(row)
    doc = {"schema": "r258_response_matrix_v1", "envs": list(envs),
           "rows": rows}
    P.write_json(P.OUT / "response_matrix.json", doc)
    return doc


if __name__ == "__main__":
    doc = build_matrix()
    print("rows", len(doc["rows"]))
