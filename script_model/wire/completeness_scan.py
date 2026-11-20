# -*- coding: utf-8 -*-
"""completeness_scan — 全量节点扫描（调用+非调用结构+效果记录）。

scan_script(doc) 返回 (calls, noncalls, effect_records)，指针为文档内
RFC6901 路径（/functions|/top_body|/effects 起），span 继承外围规范语句。
调用含完整节点引用（供分类读实参）；EffectRecord 仅记关系字段，其
handlers/view 内字符串不展开。零生产依赖。
"""
NONCALL_KINDS = ("Assign", "LocalAssign", "IfStep", "ReturnStep", "BinOp",
                 "FuncLit", "GotoStep", "LabelStep", "WhileStep",
                 "RepeatStep", "ForNumStep", "ForInStep", "DoStep")
SKIP_EFFECT_KEYS = ("creation", "register", "attrs")


def esc(token):
    return str(token).replace("~", "~0").replace("/", "~1")


def _callee_form_root_method(node):
    callee = node.get("callee") or {}
    if callee.get("node") == "Field":
        obj = callee.get("obj") or {}
        root = obj.get("id") if obj.get("node") == "Name" else None
        return "field", root, callee.get("name")
    if callee.get("node") == "Name":
        return "name", None, callee.get("id")
    if callee.get("node") in ("Call", "Invoke"):
        return "chained_call", None, None
    if callee.get("node") == "DynIndex":
        return "dynindex", None, None
    return "other", None, callee.get("node")


def _invoke_form_root_method(node):
    obj = node.get("obj") or {}
    if obj.get("node") == "Name":
        return "field", obj.get("id"), node.get("method")
    if obj.get("node") == "Field":
        return "field", None, node.get("method")
    if obj.get("node") in ("Call", "Invoke"):
        return "chained_call", None, node.get("method")
    return "other", None, node.get("method")


def walk(node, pointer, span, calls, noncalls):
    if isinstance(node, list):
        for i, item in enumerate(node):
            walk(item, f"{pointer}/{i}", span, calls, noncalls)
        return
    if not isinstance(node, dict):
        return
    kind = node.get("node")
    here = node.get("span") if isinstance(node.get("span"), int) else span
    if kind in ("Call", "Invoke"):
        if kind == "Invoke":
            form, root, method = _invoke_form_root_method(node)
        else:
            form, root, method = _callee_form_root_method(node)
        calls.append({"ptr": pointer, "node_kind": kind, "span": here,
                      "node": node, "form": form, "root": root,
                      "method": method})
    elif kind in NONCALL_KINDS:
        noncalls.append({"ptr": pointer, "node_kind": kind, "span": here})
    for key, value in node.items():
        walk(value, f"{pointer}/{esc(key)}", here, calls, noncalls)


def scan_script(doc):
    """返回 (calls, noncalls, effect_records)；调用含节点引用。"""
    calls, noncalls = [], []
    walk(doc.get("functions") or {}, "/functions", None, calls, noncalls)
    walk(doc.get("top_body") or {}, "/top_body", None, calls, noncalls)
    effect_records = []
    for index, record in enumerate(doc.get("effects") or []):
        effect_records.append({"ptr": f"/effects/{index}",
                               "record": record,
                               "span": record.get("span")})
    return calls, noncalls, effect_records
