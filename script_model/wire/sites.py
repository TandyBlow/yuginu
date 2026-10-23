# -*- coding: utf-8 -*-
"""wire.sites — 有线调用点全树扫描与 mapper 范围三分类。

- 扫描源 = functions{}.body + top_body 的规范语句树（不碰 effects/creation/attrs
  等派生索引，不重复计数）；Call 与 Invoke 双形态都收；调用点以 JSON path 寻址；
- 三分类（缺口只收第三种）：mapped=产出记录；rule_excluded=mapper 规则明确
  排除（显式非 DECK 选卡、字面量假分支不可达——真值判据与 walk._lit_truth
  同一函数；可达性语义与 walk.visit 逐位一致：真分支收口后不再访问、假分支
  连条件一起跳过、repeat 先体后测）；unsupported=mapper 不支持的位置或形态
  （top_body、Invoke、赋值目标表达式）；
- mapper 范围仪表化遍历与 map_script 同构（同一 walk.visit、同一 provenance
  驻留），只读分类不改 map_script 返回值；记录↔调用点按 (函数, span, 方法)
  组内顺序对应，atom 由此获得 site JSON path。
"""
from . import walk
from .map import (_has_const, _literal_nonpositive, _prov_key, _provenance,
                  _walk_calls)

WIRED_METHODS = ("Recover", "Destroy", "SendtoHand", "Draw", "Damage")
MAPPED, RULE_EXCLUDED, UNSUPPORTED = ("mapped", "rule_excluded", "unsupported")

# 各步骤类型的表达式扫描序——与 walk.visit 的 on_expr 调用序逐位一致；
# targets 也扫（mapper 不处理目标表达式，扫到即 unsupported，诚实留账）
_STEP_KEYS = {
    "LocalAssign": ("values", "targets"), "Assign": ("values", "targets"),
    "CallStep": ("expr",), "ReturnStep": ("values",),
    "WhileStep": ("cond", "body"), "RepeatStep": ("body", "cond"),
    "ForNumStep": ("start", "stop", "step", "body"),
    "ForInStep": ("iter_exprs", "body"), "DoStep": ("body",),
}


def _escape(token):
    """JSON Pointer (RFC 6901)：~→~0、/→~1；函数名（含点）为完整键。"""
    return token.replace("~", "~0").replace("/", "~1")


def _is_duel(node):
    if node.get("node") == "Call":
        callee = node.get("callee") or {}
        return (callee.get("obj") or {}).get("id") == "Duel", callee.get("name")
    if node.get("node") == "Invoke":
        return (node.get("obj") or {}).get("id") == "Duel", node.get("method")
    return False, None


def _scan_expr(expr, path, span, fname, out, unreachable):
    if isinstance(expr, list):
        for i, v in enumerate(expr):
            _scan_expr(v, f"{path}/{i}", span, fname, out, unreachable)
        return
    if not isinstance(expr, dict):
        return
    duel, method = _is_duel(expr)
    if duel:
        out.append({"fname": fname, "method": method, "form": expr.get("node"),
                    "path": path, "span": span, "unreachable": unreachable})
    for key, v in expr.items():
        _scan_expr(v, f"{path}/{_escape(key)}", span, fname, out, unreachable)


def _scan_block(block_ptr, block, fname, out, unreachable):
    """block_ptr 指向 Block 节点本身（JSON Pointer）；语句在 <ptr>/body/{i}。"""
    if not isinstance(block, dict):
        return
    for i, step in enumerate(block.get("body") or []):
        if not isinstance(step, dict):
            continue
        base, tag = f"{block_ptr}/body/{i}", step.get("node")
        span = step.get("span")  # 步骤 span 透传到其表达式（与 walk 一致，可为 None）
        if tag == "IfStep":
            _scan_if(step, base, span, fname, out, unreachable)
            continue
        for key in _STEP_KEYS.get(tag, ()):
            if key == "body":
                _scan_block(f"{base}/body", step.get("body"), fname,
                            out, unreachable)
            elif step.get(key) is not None:
                _scan_expr(step.get(key), f"{base}/{key}", span, fname,
                           out, unreachable)
        if tag not in _STEP_KEYS and step.get("body") is not None:
            _scan_block(f"{base}/body", step.get("body"), fname,
                        out, unreachable)


def _scan_if(step, base, span, fname, out, unreachable):
    taken = False
    for j, br in enumerate(step.get("branches") or []):
        bpath, lit = f"{base}/branches/{j}", walk._lit_truth(br.get("cond"))
        if lit is False or taken:
            dead = True  # walk：假分支连条件一起跳过；真分支收口后不可达
            _scan_expr(br.get("cond"), f"{bpath}/cond", span, fname, out, dead)
        else:
            _scan_expr(br.get("cond"), f"{bpath}/cond", span, fname, out,
                       unreachable)
            dead = unreachable
        _scan_block(f"{bpath}/body", br.get("body"), fname, out, dead)
        if lit is True:
            taken = True
    if step.get("orelse") is not None:
        dead = unreachable or taken
        _scan_block(f"{base}/orelse", step["orelse"], fname, out, dead)


def scan_sources(script):
    """规范语句树内全部 Duel 调用点（functions + top_body，JSON Pointer 寻址，
    每个 path 可回查原 JSON 节点）。"""
    out = []
    for fname, fndef in (script.get("functions") or {}).items():
        _scan_block(f"/functions/{_escape(fname)}/body", fndef.get("body"),
                    fname, out, False)
    _scan_block("/top_body", script.get("top_body"), None, out, False)
    return out


def mapper_outcomes(script):
    """map_script 同构遍历下的有线调用点裁决：[(fname, span, method, outcome)]。
    provenance 与 map_script 同一驻留，分支合并语义逐位一致。"""
    from .map import _explicit_nondeck
    outcomes, interned = [], {}

    def prov(value, bindings):
        p = _provenance(value, bindings)
        if isinstance(p, dict):
            p = interned.setdefault(_prov_key(p), p)
        return p

    for fname, fndef in (script.get("functions") or {}).items():
        found = []

        def on_expr(expr, span, bindings, fname=fname, found=found):
            calls = []
            _walk_calls(expr, calls, span)
            for name, node, sp in calls:
                if name not in WIRED_METHODS:
                    continue
                outcome = MAPPED
                if name == "SendtoHand":
                    arg0 = (node.get("args") or [{}])[0]
                    value = bindings.get(arg0.get("id")) \
                        if arg0.get("node") == "Name" else None
                    if isinstance(value, dict) and value is not walk.UNKNOWN \
                            and not _has_const(value, "LOCATION_DECK") \
                            and _explicit_nondeck(value):
                        outcome = RULE_EXCLUDED
                elif name in ("Draw", "Damage") \
                        and _literal_nonpositive(node.get("args") or []):
                    outcome = RULE_EXCLUDED  # 字面量张数/数值≤0：可证明无操作
                found.append((sp, name, outcome))
        walk.visit(fndef.get("body"), {}, on_expr, prov)
        outcomes.extend((fname, sp, name, oc) for sp, name, oc in found)
    return outcomes


def classify(script, sites=None):
    """全树调用点三分类 + mapper 记录的 site 路径分配。

    返回 (sites, uncovered, record_sites)：
    - sites: 全部 Duel 调用点（wired 分类，非 wired 原样带出供缺口清单）；
    - uncovered: wired 中 unsupported 子集；
    - record_sites: {(fname, span, method): [path]} 按组内顺序供 atom 对位。
    """
    sites = sites or scan_sources(script)
    outcomes = mapper_outcomes(script)
    outcome_lists, by_span = {}, {}
    for fname, sp, name, oc in outcomes:
        outcome_lists.setdefault((fname, sp, name), []).append(oc)
    for s in sites:
        if s["method"] in WIRED_METHODS and not s["unreachable"] \
                and s["fname"] is not None and s["form"] == "Call":
            by_span.setdefault((s["fname"], s["span"], s["method"]),
                               []).append(s)
    for key, ocs in outcome_lists.items():
        group = by_span.get(key, [])
        for s, oc in zip(group, ocs):
            s["classification"] = oc
        for s in group[len(ocs):]:
            s["classification"] = UNSUPPORTED
    for s in sites:
        if "classification" not in s:
            s["classification"] = UNSUPPORTED
    for s in sites:
        if s["unreachable"]:
            s["classification"] = RULE_EXCLUDED
    record_sites = {}
    for s in sites:
        if s.get("classification") == MAPPED:
            record_sites.setdefault((s["fname"], s["span"], s["method"]),
                                    []).append(s["path"])
    uncovered = [s for s in sites if s["classification"] == UNSUPPORTED
                 and s["method"] in WIRED_METHODS]
    return sites, uncovered, record_sites
