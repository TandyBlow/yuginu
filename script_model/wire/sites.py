# -*- coding: utf-8 -*-
"""wire.sites — 有线调用点全树扫描与 mapper 范围三分类。

- 扫描源 = functions{}.body + top_body 的规范语句树（不碰 effects/creation/attrs
  等派生索引，不重复计数）；Call 与 Invoke 双形态都收；调用点以 JSON path 寻址；
- 三分类（缺口只收第三种）：mapped=产出记录；rule_excluded=mapper 规则明确
  排除（显式非 DECK 选卡、字面量假分支不可达——真值判据与 walk._lit_truth
  同一函数；可达性语义与 walk.visit 逐位一致：真分支收口后不再访问、假分支
  连条件一起跳过、repeat 先体后测）；unsupported=mapper 不支持的位置或形态
  （top_body、Invoke、赋值目标表达式）；
- mapper 与扫描器先按原 AST 对象临时身份对齐（不落盘），避免同 span 未覆盖
  调用抢占位置；SEARCH 与 SEND_TO_HAND 各有分类，再按族分配持久 JSON Pointer。
"""
from . import walk
from .capabilities import METHOD_FAMILIES, WIRED_METHODS
from .outcomes import mapper_outcomes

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
                    "path": path, "span": span, "unreachable": unreachable,
                    "_call_id": id(expr)})
    for key, v in expr.items():
        _scan_expr(v, f"{path}/{walk.escape(key)}", span, fname, out, unreachable)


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
        _scan_block(f"/functions/{walk.escape(fname)}/body", fndef.get("body"),
                    fname, out, False)
    _scan_block("/top_body", script.get("top_body"), None, out, False)
    return out


def classify(script, sites=None):
    """全树调用点三分类 + mapper 记录的 site 路径分配。

    返回 (sites, uncovered, record_sites)：
    - sites: 全部 Duel 调用点（wired 分类，非 wired 原样带出供缺口清单）；
    - uncovered: wired 中 unsupported 子集；
    - record_sites: {(fname, span, family): [path]} 按族对位，共用 site 不互相消耗。
    """
    sites = sites or scan_sources(script)
    outcomes = {(identity, family): outcome for identity, family, outcome
                in mapper_outcomes(script)}
    for s in sites:
        statuses = s.setdefault("family_classifications", {})
        for family in METHOD_FAMILIES.get(s["method"], ()):
            if s["unreachable"]:
                statuses[family] = RULE_EXCLUDED
            else:
                statuses[family] = outcomes.get((s["_call_id"], family),
                                                UNSUPPORTED)
        if MAPPED in statuses.values():
            s["classification"] = MAPPED
        elif s["unreachable"] or (statuses and all(
                v == RULE_EXCLUDED for v in statuses.values())):
            s["classification"] = RULE_EXCLUDED
        else:
            s["classification"] = UNSUPPORTED  # 含非 wired 方法（statuses 空）
    record_sites = {}
    for s in sites:
        for family, outcome in s["family_classifications"].items():
            if outcome == MAPPED:
                record_sites.setdefault((s["fname"], s["span"], family),
                                        []).append(s["path"])
    uncovered = [s for s in sites if s["classification"] == UNSUPPORTED
                 and s["method"] in WIRED_METHODS]
    return sites, uncovered, record_sites
