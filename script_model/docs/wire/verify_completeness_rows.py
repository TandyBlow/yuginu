"""Independently reconstruct each row's semantic contract from source and taxonomy."""
from verify_completeness_source import call_parts, function, ordered_equal

GAP = {"O-ACTION": "G-action", "O-REPR-STRUCT": "G-structure", "O-DECL-ATTR": "G-decl",
       "O-TRIGGER": "G-trigger", "O-CONDITION": "G-condition", "O-COST": "G-cost",
       "O-TARGET": "G-target", "O-OPERATION": "G-oper", "O-LIMIT": "G-limit",
       "O-DURATION": "G-duration", "O-REG": "G-reg", "O-DEP": "G-dep",
       "O-IDENT": "G-identity", "O-UNCLASSIFIED-GAP": "G-review", "O-FIDELITY": "G-fidelity"}
REASON = "尚无满足该义务的表示及闭合证据"
FAMILIES = {"Recover": ["LP_RECOVER"], "Destroy": ["DESTROY"],
            "SendtoHand": ["SEARCH", "SEND_TO_HAND"], "Draw": ["DRAW"],
            "Damage": ["LP_DAMAGE"], "SendtoGrave": ["SEND_TO_GY"],
            "Remove": ["BANISH"], "SendtoDeck": ["SEND_TO_DECK"],
            "SpecialSummon": ["SPECIAL_SUMMON"], "SpecialSummonStep": ["SPECIAL_SUMMON_STEP"],
            "SpecialSummonComplete": ["SPECIAL_SUMMON_COMPLETE"]}


def check_row(row, path, digest, ptr, node_info, all_nodes, classifier, catalog, refs):
    kind, span, node = node_info
    expected = {"path": path, "ptr": ptr, "node_kind": kind, "source_sha256": digest,
                "span": span, "lua_line": None,
                "callee": {"form": "noncall", "receiver_lexical": None, "method": None},
                "identity": {"status": "not_applicable", "object_type": None, "candidates": []},
                "evidence_req": "source_correspondence", "primary_class": "noncall_structure",
                "roles": ["structure"], "obligations": ["O-REPR-STRUCT"], "arg_evidence": {},
                "function": function(ptr), "rule_id": "noncall_structure"}
    if kind in ("Call", "Invoke"):
        form, root, method = call_parts(node)
        evidence = {"Duel": "proven_duel", "Effect": "proven_effect", "aux": "proven_aux"}.get(root, "unproven")
        expected.update(classifier(node, root, evidence))
        expected["callee"] = {"form": form, "receiver_lexical": root, "method": method}
    elif kind == "EffectRecord":
        from rules_sets import SET_ROLE
        expected.update(primary_class="effect_record", roles=["lifecycle"], obligations=["O-REG"],
                        origin=node.get("origin"), clone_of=node.get("clone_of"), creation_ptr=ptr + "/creation",
                        source_candidates=[p for p, (k, s, n) in all_nodes.items()
                                           if k in ("Call", "Invoke") and s == span and n == node.get("creation")],
                        register_ptrs=[f"{ptr}/register/{i}" for i in range(len(node.get("register", [])))],
                        attrs=[{"set": a.get("set"), "span": a.get("span"),
                                "role": SET_ROLE.get(a.get("set"), "unclassified"),
                                "args_ptr": f"{ptr}/attrs/{i}/args"} for i, a in enumerate(node.get("attrs", []))],
                        handlers=node.get("handlers", {}), view=node.get("view"),
                        unexplained=node.get("unexplained"))
    elif kind == "SourceRef":
        expected.update(primary_class="lua_to_v2_fidelity", roles=["source_fidelity"], obligations=["O-FIDELITY"])
    expected["rule_id"] = expected["primary_class"]
    expected["translation"] = translations(expected, catalog, refs)
    ordered_equal(row, expected, f"row contract: {path}#{ptr}")


def translations(row, catalog, refs):
    result = []
    cls = row["primary_class"]
    for obligation in row["obligations"]:
        role = next((r for r in row["roles"] if catalog["role_to_obligation"].get(r) == obligation), None)
        identity = f"{row['path']}#{row['ptr']}#{obligation}" + (f"#{role}" if role else "")
        gid = GAP[obligation]
        if obligation == "O-DEP":
            if cls in ("chained_call", "dynamic_call"):
                gid = "G-dynamic"
            elif cls in ("name_call", "local_helper", "helper_call"):
                gid = "G-helper"
        inst = {"id": identity, "obligation": obligation, "status": "gap", "representation": None,
                "evidence_kind": "source_pointer", "deps": [], "gap_id": gid, "basis": None}
        families = FAMILIES.get(row["callee"]["method"], [])
        matched = [r for r in refs.get((row["path"], row["ptr"]), [])
                   if r["function"] == row["function"] and r["script_sha256"] == row["source_sha256"]
                   and r["atom_type"] in families]
        if len(matched) != len(refs.get((row["path"], row["ptr"]), [])):
            matched = []
        if cls == "wired_action" and obligation == "O-ACTION" and matched:
            inst.update(status="translated", representation={"kind": "atom", "artifact": "v8_atoms", "key": matched},
                        evidence_kind="output_record", gap_id=None)
        elif cls == "text_only" and obligation == "O-REPR-STRUCT":
            inst.update(status="not_applicable", basis="aux.Stringid 仅表示显示文本标识；实参节点另行入账", gap_id=None)
        elif obligation == "O-IDENT" and row["identity"]["status"] == "proven":
            inst.update(status="not_applicable", basis="冻结规则证明静态接收者身份", gap_id=None)
        elif obligation == "O-UNCLASSIFIED-GAP":
            inst["status"] = "unproven"
        result.append(inst)
    return result
