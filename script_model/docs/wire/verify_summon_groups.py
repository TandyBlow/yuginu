"""Independent source-contract checks for emitted Step/Complete candidate groups."""
from verify_export_v4 import resolve

EXITS = {"ReturnStep", "BreakStep", "GotoStep", "LabelStep", "FuncLit", "LocalFuncDef"}
ENGINES = {"Duel", "Card", "Group", "Effect", "Debug", "math", "string", "table", "bit", "bit32"}
BUILTINS = {"pairs", "ipairs", "next", "type", "tonumber", "tostring", "select", "unpack"}
LOOPS = {"WhileStep", "RepeatStep", "ForNumStep", "ForInStep"}


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def check_groups(script, path, records, groups):
    by_site = {a["site"]: a for a in records if a.get("summon_phase")}
    used_steps, used_completes = set(), set()
    for group in groups:
        assert group["path"] == path and group["status"] == "source_group_candidate"
        assert group["runtime_iterations"] is None and group["successful_summons"] is None
        complete = group["complete_site"]
        assert complete.endswith("/expr") and by_site[complete]["summon_phase"] == "complete"
        assert complete not in used_completes
        used_completes.add(complete)
        owner, position = complete[:-5].rsplit("/body/", 1)
        complete_index = int(position)
        assert group["id"] == path + "#" + complete
        assert group["step_sites"] and len(group["step_sites"]) == len(set(group["step_sites"]))
        regions = [r["site"] for r in group["regions"]]
        indices = []
        for region in regions:
            parent, index = region.rsplit("/body/", 1)
            assert parent == owner and int(index) < complete_index
            indices.append(int(index))
        for site in group["step_sites"]:
            assert site not in used_steps and by_site[site]["summon_phase"] == "step"
            assert any(site.startswith(region + "/") for region in regions)
            used_steps.add(site)
        for site in group["step_sites"] + [complete]:
            assert by_site[site]["function"] == group["function"]
            assert by_site[site]["protocol_group"] == group["id"]
            assert by_site[site]["protocol_status"] == "source_group_candidate"
        block = resolve(script, owner)
        span_completes = []
        for statement in block["body"][min(indices):complete_index + 1]:
            for node in nodes(statement):
                assert node.get("node") not in EXITS | {"Invoke"}
                if node.get("node") != "Call":
                    continue
                callee = node.get("callee") or {}
                obj = callee.get("obj") or {}
                assert ((callee.get("node") == "Name" and callee.get("id") in BUILTINS)
                        or (callee.get("node") == "Field" and obj.get("node") == "Name"
                            and obj.get("id") in ENGINES))
                if obj.get("id") == "Duel":
                    assert callee.get("name") not in {"SpecialSummon", "SpecialSummonRule",
                                                       "BreakEffect", "LoadScript"}
                    if callee.get("name") == "SpecialSummonComplete":
                        span_completes.append(node)
        # 生产代码把嵌套/表达式 Complete 当边界：跨度内再次出现即回归
        assert len(span_completes) == 1 and span_completes[0] is resolve(script, complete), \
            "nested or foreign SpecialSummonComplete inside span must block the group"
        assert group["conditional"] == any(r["flags"]["conditional"] for r in group["regions"])
        assert group["looped"] == any(r["flags"]["looped"] for r in group["regions"])
    for atom in by_site.values():
        if atom["summon_phase"] == "direct":
            assert atom["protocol_status"] == "direct_api_call" and atom["protocol_group"] is None
        elif atom["protocol_status"] == "source_group_candidate":
            assert atom["site"] in used_steps | used_completes
        else:
            assert atom["protocol_status"] == "unresolved" and atom["protocol_group"] is None
            assert atom["protocol_reason"]
    return len(used_steps), len(used_completes)
