"""Completeness audit: conservative obligations and source accounting."""
GAP_FOR = {
    "O-ACTION": ("G-action", "action_family"),
    "O-REPR-STRUCT": ("G-structure", "field"),
    "O-DECL-ATTR": ("G-decl", "declaration"),
    "O-TRIGGER": ("G-trigger", "declaration"),
    "O-CONDITION": ("G-condition", "declaration"),
    "O-COST": ("G-cost", "declaration"),
    "O-TARGET": ("G-target", "declaration"),
    "O-OPERATION": ("G-oper", "declaration"),
    "O-LIMIT": ("G-limit", "declaration"),
    "O-DURATION": ("G-duration", "declaration"),
    "O-REG": ("G-reg", "field"),
    "O-DEP": ("G-dep", "dependency"),
    "O-IDENT": ("G-identity", "identity_unproven"),
    "O-UNCLASSIFIED-GAP": ("G-review", "needs_review"),
    "O-FIDELITY": ("G-fidelity", "field"),
}
REASON = {key: "尚无满足该义务的表示及闭合证据" for key in GAP_FOR}


def instances_for(row, refs=()):
    from .completeness_rules import ROLE_OBLIGATION
    result = []
    for obligation in row["obligations"]:
        role = next((r for r in row["roles"]
                     if ROLE_OBLIGATION.get(r) == obligation), None)
        identifier = f"{row['path']}#{row['ptr']}#{obligation}"
        if role:
            identifier += f"#{role}"
        gid, _ = gap_for(row["primary_class"], obligation)
        inst = {"id": identifier, "obligation": obligation, "status": "gap",
                "representation": None, "evidence_kind": "source_pointer",
                "deps": [], "gap_id": gid, "basis": None}
        if (row["primary_class"] == "wired_action"
                and obligation == "O-ACTION" and refs):
            inst.update(status="translated", gap_id=None,
                        representation={"kind": "atom", "artifact": "v8_atoms",
                                        "key": list(refs)},
                        evidence_kind="output_record")
        elif (row["primary_class"] == "text_only"
                and obligation == "O-REPR-STRUCT"):
            inst.update(status="not_applicable", gap_id=None,
                        basis="aux.Stringid 仅表示显示文本标识；实参节点另行入账")
        elif obligation == "O-IDENT" and row["identity"]["status"] == "proven":
            inst.update(status="not_applicable", gap_id=None,
                        basis="冻结规则证明静态接收者身份")
        elif obligation == "O-UNCLASSIFIED-GAP":
            inst["status"] = "unproven"
        result.append(inst)
    return result


def gap_for(primary, obligation):
    if obligation == "O-DEP" and primary in ("chained_call", "dynamic_call"):
        return "G-dynamic", "dynamic"
    if obligation == "O-DEP" and primary in ("name_call", "local_helper", "helper_call"):
        return "G-helper", "helper"
    return GAP_FOR[obligation]


def gap_kind(gid):
    return {"G-dynamic": "dynamic", "G-helper": "helper"}.get(gid) or next(
        kind for ident, kind in GAP_FOR.values() if ident == gid)
