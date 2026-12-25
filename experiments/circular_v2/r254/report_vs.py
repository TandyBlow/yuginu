"""Attach firefighter/VS F1-F6 fields to the vs report."""
from experiments.circular_v2.r254 import counterfactual as CF
from experiments.circular_v2.r254 import hosts as H, multiprob as MP
from experiments.circular_v2.r254 import paths as P, profile as PR


def attach_vs(vs, vd, ax, eng):
    ff_axis = [a for a in ax["axes"]
               if 38339996 in a["cards"] and 64612053 in a["cards"]]
    vs["F1_auto_identification"] = {
        "found": bool(ff_axis),
        "axes": [{"id": a["id"], "kind": a["meta"]["kind"], "cards": a["cards"],
                  "roles": a.get("roles"), "outputs": a["outputs"],
                  "meta": {k: v for k, v in a["meta"].items() if k in (
                      "relation_type", "enabler", "targets", "enabler_conditions",
                      "external_trigger_required", "enabler_realized_outputs",
                      "payoff_outputs")}} for a in ff_axis],
        "ff_profile": {k: PR.profile(38339996)[k] for k in (
            "name", "attr_name", "level", "type", "outputs", "flags", "needs",
            "conditions")},
        "fighter_profile": {k: PR.profile(64612053)[k] for k in (
            "name", "attr_name", "level", "type", "outputs", "flags",
            "conditions")}}
    vs["F2_independent_outputs"] = {
        "ff_realized": PR.profile(38339996)["outputs"]["realized"],
        "ff_conditional": PR.profile(38339996)["outputs"]["conditional"],
        "fighter_realized": PR.profile(64612053)["outputs"]["realized"],
        "fighter_conditional": PR.profile(64612053)["outputs"]["conditional"],
        "shared_dependency": ff_axis[0]["meta"].get("relations") if ff_axis else []}
    vs["F3_counterfactuals"] = CF.firefighter_counterfactuals(vd)
    vs["F4_engine_cases"] = {k: v for k, v in eng["cases"].items()
                             if k.startswith("ff_")}
    vs["F5_copy_table"] = MP.ff_copy_table(vd)
    vs["F6_hosts"] = H.host_report()

    P.write_json(P.OUT / "vs_axis_report.json", vs)
    print("vs F6 hosts", vs["F6_hosts"]["summary"])
