"""Verifier-side mirrors for S2: gate scan + walk-timing replay rules.

零生产导入——与 wire/targets_gates.py、wire/walk.py 同规则独立书写。
本模块只提供无语义的镜像原语：指针文档序、失效区域扫描与查询、
walk 的分支合并/循环降级绑定规则（供 verify_targets_eval 重放）。
"""


SELECT_REGIONS = {"SelectMatchingCard": (3, 4), "SelectTarget": (3, 4),
                  "GetMatchingGroup": (2, 3), "GetFieldGroup": (1, 2)}
ENGINE_VALUE_APIS = {"GetFirstTarget", "GetAttacker", "GetAttackTarget",
    "GetTargetsRelateToChain", "GetChainInfo", "GetFusionMaterial",
    "GetReleaseGroup", "CreateToken", "SelectFusionMaterial",
    "GetFirstMatchingCard", "GetDecktopGroup", "GetFieldCard"}
DERIVE_METHODS = {"GetFirst", "GetNext", "Filter", "SelectSubGroup", "Select",
    "FilterSelect", "RandomSelect", "SelectWithSumEqual", "GetMaxGroup"}
RECEIVER_ENGINE_METHODS = {"GetHandler", "GetBattleTarget",
    "GetFirstCardTarget", "GetEquipTarget", "GetOverlayGroup"}
CORES = ("select", "handler_param", "engine_value")

def resolve(doc, pointer):
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def ptr_index(node, ptr, out):
    if isinstance(node, dict):
        out[id(node)] = ptr
        for k, v in node.items():
            ptr_index(v, f"{ptr}/{k.replace('~', '~0').replace('/', '~1')}",
                      out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            ptr_index(v, f"{ptr}/{i}", out)


def pair_names(node, out):
    if isinstance(node, dict):
        if node.get("node") in ("LocalAssign", "Assign"):
            vals = node.get("values") or []
            for i, t in enumerate(node.get("targets") or []):
                if isinstance(t, dict) and t.get("node") == "Name"                         and i < len(vals) and isinstance(vals[i], dict):
                    out[id(vals[i])] = t["id"]
        for v in node.values():
            pair_names(v, out)
    elif isinstance(node, list):
        for v in node:
            pair_names(v, out)


def ptr_key(ptr):
    out = []
    for seg in ptr.split("/"):
        out.append((0, int(seg), "") if seg.isdigit() else (1, 0, seg))
    return out


def collect_writes(node, base, out):
    if not isinstance(node, dict):
        return
    if node.get("node") in ("LocalAssign", "Assign"):
        vals = node.get("values") or []
        for i, t in enumerate(node.get("targets") or []):
            if isinstance(t, dict) and t.get("node") == "Name" \
                    and i < len(vals):
                out.setdefault(t["id"], []).append(f"{base}/targets/{i}")
    for k, v in node.items():
        if k in ("targets", "values"):
            continue
        _writes_child(v, f"{base}/{k}", out)


def _writes_child(v, ptr, out):
    if isinstance(v, dict):
        if v.get("node") in ("FuncLit", "LocalFuncDef"):
            return
        collect_writes(v, ptr, out)
    elif isinstance(v, list):
        for i, ch in enumerate(v):
            _writes_child(ch, f"{ptr}/{i}", out)


def scan_regions(node, ptr, loops, closures):
    if not isinstance(node, dict):
        return
    tag = node.get("node")
    if tag in ("ForNumStep", "ForInStep", "WhileStep", "RepeatStep"):
        writes = {}
        collect_writes(node.get("body"), f"{ptr}/body", writes)
        if tag == "ForNumStep":
            vars_ = {node.get("var")} if node.get("var") else set()
        else:
            vars_ = set(node.get("targets") or [])
        loops.append((ptr, tag, vars_, writes))
    elif tag == "FuncLit":
        writes = {}
        collect_writes(node.get("body"), f"{ptr}/body", writes)
        closures.append((ptr, set(node.get("params") or []), writes))
    for k, v in node.items():
        _regions_child(v, f"{ptr}/{k}", loops, closures)


def _regions_child(v, ptr, loops, closures):
    if isinstance(v, dict):
        scan_regions(v, ptr, loops, closures)
    elif isinstance(v, list):
        for i, ch in enumerate(v):
            _regions_child(ch, f"{ptr}/{i}", loops, closures)


def gate_check(loops, closures, use_ptr, name):
    for def_ptr, params, writes in closures:
        if use_ptr.startswith(def_ptr + "/"):
            return "closure_parameter" if name in params \
                else "closure_capture"
    for def_ptr, _params, writes in closures:
        if name in writes and ptr_key(use_ptr) > ptr_key(def_ptr):
            return "closure_write"
    for ptr, tag, vars_, writes in loops:
        in_body = use_ptr.startswith(ptr + "/body/")
        in_cond = use_ptr.startswith(ptr + "/cond")
        if not in_body and not in_cond:
            continue
        if name in vars_:
            return "loop_variable"
        if in_cond and tag == "WhileStep" and name in writes:
            return "loop_rebind"  # while 条件跨迭代可见体写入
        for wptr in writes.get(name, ()):
            if ptr_key(wptr) > ptr_key(use_ptr):
                return "loop_rebind"
    return None


def namespace_shadowed(loops, closures, use_ptr, name):
    for def_ptr, params, _writes in closures:
        if use_ptr.startswith(def_ptr + "/") and name in params:
            return True
    for ptr, _tag, vars_, _writes in loops:
        if use_ptr.startswith(ptr + "/body/") and name in vars_:
            return True
    return False


def lit_truth(cond):
    if isinstance(cond, dict) and cond.get("node") == "Lit":
        v = cond.get("value")
        return v is not None and v is not False
    return None


def merge_writes(bindings, visited, taken, open_path, all_w):
    """walk._visit_if 合并规则镜像：必然分支生效，否则同源保留。"""
    sure = next(((c, w) for c, w, s in visited if s), None)
    if sure is not None:
        for n in sure[1]:
            bindings[n] = sure[0].get(n, UNKNOWN_)
    else:
        for n in all_w:
            vals = [c.get(n, UNKNOWN_) for c, w, _s in visited if n in w]
            same = (len(vals) == len(visited) and not open_path
                    and len({id(v) for v in vals}) == 1)
            bindings[n] = vals[0] if same else UNKNOWN_


class UNKNOWN_:
    """绑定哨兵（walk.UNKNOWN 镜像；独立类避免任何生产导入）。"""


def degrade_zero_or_more(child_written, bindings):
    """walk._zero_or_more 镜像：体外层名写入降 UNKNOWN。"""
    for n in child_written:
        if n in bindings:
            bindings[n] = UNKNOWN_
