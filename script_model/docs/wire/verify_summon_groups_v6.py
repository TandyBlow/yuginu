"""Independent v6 group checks: structure, member cross-refs, span provenance."""
from verify_export_v4 import resolve

from verify_receiver_env_v6 import (BUILTINS, ENGINES, EXITS, child_blocks,
                                    invoke_native, walk)


def iter_stmts(step, base):
    """(语句指针, 语句自有 Invoke 列表)；子块语句递归，FuncLit 体属外层。"""
    nested = {id(b) for _p, b in child_blocks(step, base)}
    own = []

    def collect(n):
        if isinstance(n, list):
            for v in n:
                collect(v)
        elif isinstance(n, dict) and id(n) not in nested:
            if n.get("node") == "Invoke":
                own.append(n)
            for v in n.values():
                collect(v)

    collect(step)
    yield base, own
    for ptr, body in child_blocks(step, base):
        if isinstance(body, dict):
            for i, st in enumerate(body.get("body") or []):
                if isinstance(st, dict):
                    yield from iter_stmts(st, f"{ptr}/body/{i}")


def check_groups(script, path, records, groups, snaps):
    """组结构自洽（同块/同函数/序/唯一 Complete/成员互指/flags）+ 跨度内
    全部 Invoke 经独立接收者判据可证原生 + 分区（direct/组内/unresolved）。"""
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
        assert indices == sorted(set(indices)), f"regions 乱序/重复 {group['id']}"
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
        for index in range(min(indices), complete_index + 1):
            statement = block["body"][index]
            statement_ptr = f"{owner}/body/{index}"
            for _p, node in walk(statement):
                assert node.get("node") not in EXITS
                if node.get("node") != "Call":
                    continue
                callee = node.get("callee") or {}
                obj = callee.get("obj") or {}
                assert ((callee.get("node") == "Name"
                         and callee.get("id") in BUILTINS)
                        or (callee.get("node") == "Field"
                            and obj.get("node") == "Name"
                            and obj.get("id") in ENGINES))
                if obj.get("id") == "Duel":
                    assert callee.get("name") not in {"SpecialSummon",
                                                      "SpecialSummonRule",
                                                      "BreakEffect", "LoadScript"}
                    if callee.get("name") == "SpecialSummonComplete":
                        span_completes.append(node)
            for stmt_ptr, invokes in iter_stmts(statement, statement_ptr):
                env = snaps.get(stmt_ptr, {})
                for e in invokes:
                    assert invoke_native(e, env), f"跨度内不可证 Invoke {stmt_ptr}"
        assert len(span_completes) == 1 and span_completes[0] is resolve(script, complete), \
            "跨度内嵌套 Complete 必须阻断"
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
