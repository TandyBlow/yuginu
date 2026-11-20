"""Same-function structural Step/Complete candidates, without execution/count proofs."""
from .receiver_provenance import step_invoke_classes
from .summon_structure import blockers, child_blocks, context_flags
from .summon import SUMMON_PHASE
from .walk import escape


def _barriers(step, base, allowed, snapshots, stats):
    """opaque_invoke 仅当子树全部 Invoke 接收者可证原生时移除（接收者
    provenance）；放行/阻断计数入 stats（账目三格+释放语句数）。"""
    reasons = blockers(step, base, allowed)
    if snapshots is None or "opaque_invoke" not in reasons:
        return reasons
    classes = step_invoke_classes(step, base, snapshots)
    for c in classes:
        stats[c] += 1
    if classes and all(c == "passed_native" for c in classes):
        stats["invoke_barriers_released"] += 1
        return [r for r in reasons if r != "opaque_invoke"]
    return reasons


def annotate_protocol(script, atoms, sites=(), snapshots=None, stats=None):
    """结构组组合。snapshots=receiver_provenance.build_env 产物（None=不
    放行，opaque_invoke 全阻断）；stats 就地累计 Invoke 接收者三格计数与
    释放语句数，供 coverage.special_summon_protocol 入账。"""
    stats = stats if stats is not None else {
        "passed_native": 0, "blocked_unprovable": 0,
        "blocked_user_value": 0, "invoke_barriers_released": 0}
    protocol = [a for a in atoms if a.get("summon_phase") in ("step", "complete")]
    if not protocol:
        return []
    for record in protocol:
        record["protocol_reason"] = "no_same_block_completion" if record["summon_phase"] \
            == "step" else "completion_without_local_steps"
    groups = []
    allowed_sites = {a["site"] for a in atoms if a.get("summon_phase")}
    allowed_sites.update(s["path"] for s in sites if s["method"] in SUMMON_PHASE
                         and s["classification"] == "rule_excluded")

    def mark(records, reason):
        for record in records:
            if record["protocol_group"] is None:
                record["protocol_reason"] = reason

    def process(block, pointer, function, inherited=()):
        pending, regions = [], []
        for i, step in enumerate((block or {}).get("body") or []):
            if not isinstance(step, dict):
                continue
            base = pointer + f"/body/{i}"
            members = [a for a in atoms if a.get("function") == function
                       and (a.get("site") or "").startswith(base + "/")
                       and a.get("summon_phase")]
            steps = [a for a in members if a["summon_phase"] == "step"]
            completes = [a for a in members if a["summon_phase"] == "complete"]
            direct = any(a["summon_phase"] == "direct" for a in members)
            barriers = _barriers(step, base, allowed_sites, snapshots, stats)
            root_complete = next((a for a in completes if a["site"] == base + "/expr"), None)
            if root_complete and len(members) == 1 and not barriers:
                if pending:
                    flags = {k: any(r["flags"][k] for r in regions)
                             for k in ("conditional", "looped")}
                    identity = root_complete["path"] + "#" + root_complete["site"]
                    group = {"id": identity, "path": root_complete["path"],
                             "function": function, "status": "source_group_candidate",
                             "step_sites": [a["site"] for a in pending],
                             "complete_site": root_complete["site"], "regions": regions,
                             **flags, "runtime_iterations": None, "successful_summons": None}
                    groups.append(group)
                    for record in pending + [root_complete]:
                        record.update(protocol_group=identity, protocol_status="source_group_candidate",
                                      protocol_reason=None)
                pending, regions = [], []
            elif completes:
                mark(pending, "nested_or_expression_completion_boundary")
                mark(steps + completes, "nested_or_expression_completion_boundary")
                pending, regions = [], []
                for child, body, kind in child_blocks(step, base):
                    process(body, child, function, inherited + (kind,))
            elif barriers or direct:
                reason = "+".join(barriers) if barriers else "direct_summon_boundary"
                mark(pending + steps, reason)
                pending, regions = [], []
            elif steps:
                pending.extend(steps)
                regions.append({"site": base, "flags": context_flags(step, base, inherited)})
        mark(pending, "no_same_block_completion")

    functions = {a["function"] for a in protocol}
    for function, definition in (script.get("functions") or {}).items():
        if function in functions:
            process(definition.get("body"), "/functions/" + escape(function) + "/body", function)
    return groups
