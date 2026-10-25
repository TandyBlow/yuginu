# -*- coding: utf-8 -*-
"""wire.targets_gates — 严格来源的位置闸门（R1 绑定与执行边界）。

静态扫描单函数体，产出两类失效区域；分类时按使用点指针查询：
- 循环：for-in/for-num 变量在体内遮蔽外层绑定（loop_variable）；体内
  任一后序写入使先行使用在后续迭代失真（loop_rebind，use<write 文档序）；
  While/Repeat 条件与体同账（条件晚于体求值）。
- 闭包：FuncLit 体内名字只认闭包形参（closure_parameter），其余保守
  unknown（closure_capture——外层绑定不穿透未展开闭包）；闭包体写入的
  名字自定义点起失效（closure_write，捕获写入不可证时点）。
指针文档序：数值段按整数比较（块内语句序足够）；写入账不深入闭包子树。
"""


def ptr_key(ptr):
    out = []
    for seg in ptr.split("/"):
        out.append((0, int(seg), "") if seg.isdigit() else (1, 0, seg))
    return out


def _writes(node, base, out):
    """收集子树内全部 Name 赋值写入：名字 → [写入指针]；跳过闭包子树。"""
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
        _walk_writes(v, f"{base}/{k}", out)


def _walk_writes(v, ptr, out):
    if isinstance(v, dict):
        if v.get("node") in ("FuncLit", "LocalFuncDef"):
            return
        _writes(v, ptr, out)
    elif isinstance(v, list):
        for i, ch in enumerate(v):
            _walk_writes(ch, f"{ptr}/{i}", out)


def _scan(node, ptr, loops, closures):
    if not isinstance(node, dict):
        return
    tag = node.get("node")
    if tag in ("ForNumStep", "ForInStep", "WhileStep", "RepeatStep"):
        writes = {}
        _writes(node.get("body"), f"{ptr}/body", writes)
        if tag == "ForNumStep":
            vars_ = {node.get("var")} if node.get("var") else set()
        else:
            vars_ = set(node.get("targets") or [])
        loops.append((ptr, vars_, writes))
    elif tag == "FuncLit":
        writes = {}
        _writes(node.get("body"), f"{ptr}/body", writes)
        closures.append((ptr, set(node.get("params") or []), writes))
    for k, v in node.items():
        _scan_child(v, f"{ptr}/{k}", loops, closures)


def _scan_child(v, ptr, loops, closures):
    if isinstance(v, dict):
        _scan(v, ptr, loops, closures)
    elif isinstance(v, list):
        for i, ch in enumerate(v):
            _scan_child(ch, f"{ptr}/{i}", loops, closures)


class Gates:
    """单函数严格闸门：check(使用点指针, 名字) → 失效理由或 None。"""

    def __init__(self, body, base):
        self.loops, self.closures = [], []
        _scan(body, base, self.loops, self.closures)

    def check(self, use_ptr, name):
        for def_ptr, params, _writes in self.closures:
            if use_ptr.startswith(def_ptr + "/"):
                return "closure_parameter" if name in params \
                    else "closure_capture"
        for def_ptr, _params, writes in self.closures:
            if name in writes and ptr_key(use_ptr) > ptr_key(def_ptr):
                return "closure_write"
        for ptr, vars_, writes in self.loops:
            inside = use_ptr.startswith(ptr + "/body/") \
                or use_ptr.startswith(ptr + "/cond")
            if not inside:
                continue
            if name in vars_:
                return "loop_variable"
            for wptr in writes.get(name, ()):
                if ptr_key(wptr) > ptr_key(use_ptr):
                    return "loop_rebind"
        return None
