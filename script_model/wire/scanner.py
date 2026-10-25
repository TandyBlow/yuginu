# -*- coding: utf-8 -*-
"""wire.scanner — 位置化引用扫描：绑定按源码位置求值（先值后绑、
后写覆盖），闭包/局部函数体不成边，函数字段覆写自该点失效。"""
from .references import (SELF, SHADOWED, TOP, _api, _field_key, _is_getid,
                         card_context, root_state)
from .walk import escape


class _Scanner:
    """按语句位置扫描一个函数体：维护 binds/dead，产边与动态计数。"""

    def __init__(self, keys, top, fname, edges, dynamic, namespace=False):
        self.namespace = namespace  # 顶层 TableLit=命名空间自声明
        self.keys, self.top, self.fname = keys, top, fname
        self.binds, self.dead = dict(top), set()
        self.edges, self.dynamic = edges, dynamic
        self._frame = set()  # 当前线性段写入名（构造出口降级用）

    def _value(self, node, ptr, consumer, arg_index, receiver):
        key, root = _field_key(node)
        if key and key in self.keys and key not in self.dead \
                and root_state(root, self.binds, self.keys) == SELF:
            self.edges.append(dict(src=self.fname, dst=key,
                                   mechanism="value_arg", consumer=consumer,
                                   arg_index=arg_index, ptr=ptr,
                                   receiver=receiver))
        elif isinstance(node, dict) and node.get("node") == "Name" \
                and node.get("id") in self.keys \
                and node.get("id") not in self.binds:
            self.edges.append(dict(src=self.fname, dst=node["id"],
                                   mechanism="value_arg", consumer=consumer,
                                   arg_index=arg_index, ptr=ptr,
                                   receiver=receiver))
        self.expr(node, ptr)  # 实参内嵌套调用/引用递归扫描

    def expr(self, node, ptr):
        if isinstance(node, list):
            for i, v in enumerate(node):
                self.expr(v, f"{ptr}/{i}")
            return
        if not isinstance(node, dict) \
                or node.get("node") in ("FuncLit", "LocalFuncDef"):
            return  # 闭包/局部函数体：词法定义≠执行，不成边
        tag = node.get("node")
        if tag in ("IfStep", "WhileStep", "RepeatStep", "ForNumStep",
                   "ForInStep", "DoStep", "Block"):
            self._nested(node, ptr)
            return
        if tag == "Call":
            callee = node.get("callee") or {}
            key, root = _field_key(callee)
            if callee.get("node") == "Name" and callee.get("id") in self.keys \
                    and callee.get("id") not in self.binds:
                self.edges.append(dict(src=self.fname, dst=callee["id"],
                                       mechanism="call",
                                       consumer=callee["id"],
                                       arg_index=None, ptr=ptr + "/callee",
                                       receiver=None))
            elif key and key in self.keys and key not in self.dead \
                    and root_state(root, self.binds, self.keys) == SELF:
                self.edges.append(dict(src=self.fname, dst=key,
                                       mechanism="call", consumer=key,
                                       arg_index=None, ptr=ptr + "/callee",
                                       receiver=None))
            elif callee.get("node") not in ("Name", "Field"):
                self.dynamic.append(1)
            api = _api(callee)
            if api.startswith("aux."):  # 普通工厂调用也入账（lib pass-through）
                self.edges.append(dict(src=self.fname, dst=api,
                                       mechanism="aux_call", consumer=api,
                                       arg_index=None, ptr=ptr + "/callee",
                                       receiver=None))
            for i, a in enumerate(node.get("args") or []):
                self._value(a, f"{ptr}/args/{i}", api, i, None)
        elif tag == "Invoke":
            obj = node.get("obj") or {}
            receiver = obj.get("id") if obj.get("node") == "Name" else None
            self.expr(obj, ptr + "/obj")
            for i, a in enumerate(node.get("args") or []):
                self._value(a, f"{ptr}/args/{i}",
                            "invoke:" + str(node.get("method")), i, receiver)
        for k, v in node.items():
            if k not in ("callee", "args", "obj"):
                self.expr(v, f"{ptr}/{escape(k)}")

    def _scoped(self, body_scan):
        """拷贝进入/出口保守降级：体内绑定写不按分支泄漏，但任一路径
        写过的名字出构造后降 other（路径相关值不可证=保守丢失不误认）。
        返回体内写入名集（供外层帧继续追踪）。"""
        snap_binds, snap_frame = dict(self.binds), self._frame
        self._frame = set()
        body_scan()
        written, self._frame = self._frame, snap_frame
        self.binds = snap_binds
        for n in written:
            self.binds[n] = "other"
        snap_frame |= written
        return written

    def _nested(self, node, ptr):
        """嵌套语句：If 各分支独立拷贝进入（兄弟互不泄漏）；循环体/If/
        DoStep 出口按写入集降级；While/Repeat 条件在体后（降级视角）。"""
        tag = node.get("node")
        if tag == "IfStep":
            merged = set()
            for j, br in enumerate(node.get("branches") or []):
                def branch(j=j, br=br):
                    self.expr(br.get("cond"), f"{ptr}/branches/{j}/cond")
                    self.block(br.get("body"), f"{ptr}/branches/{j}/body")
                merged |= self._scoped(branch)
            if node.get("orelse") is not None:
                merged |= self._scoped(
                    lambda: self.block(node["orelse"], ptr + "/orelse"))  # noqa
        elif tag in ("WhileStep", "RepeatStep"):
            # 条件在体之后求值（repeat 至少晚体一轮；while 第 2+ 轮亦然，
            # 首轮按降级保守）；_scoped 出口降级后再扫条件。
            def loop_body():
                self.block(node.get("body"), ptr + "/body")
            self._scoped(loop_body)
            self.expr(node.get("cond"), ptr + "/cond")
        elif tag == "ForNumStep":
            for k in ("start", "stop", "step"):
                self.expr(node.get(k), f"{ptr}/{k}")
            def num_body():
                self.binds[node.get("var")] = "other"
                self._frame.add(node.get("var"))
                self.block(node.get("body"), ptr + "/body")
            self._scoped(num_body)
        elif tag == "ForInStep":
            def in_body():
                self.expr(node.get("iter_exprs"), ptr + "/iter_exprs")
                self.binds.update({t: "other" for t in node.get("targets") or []})
                self._frame.update(node.get("targets") or [])
                self.block(node.get("body"), ptr + "/body")
            self._scoped(in_body)
        elif tag == "DoStep":
            # 体是真正的 Block（此前误把语句节点当 Block 枚举键，整块漏扫）
            self._scoped(lambda: self.block(node.get("body"),
                                            ptr + "/body"))
        else:
            self.block(node, ptr)

    def block(self, block, base):
        for i, step in enumerate((block or {}).get("body") or []):
            if not isinstance(step, dict):
                continue
            ptr = f"{base}/body/{i}"
            tag = step.get("node")
            if tag in ("LocalAssign", "Assign"):
                if step.get("values") is not None:
                    self.expr(step["values"], ptr + "/values")
                for i, t in enumerate(step.get("targets") or []):
                    if isinstance(t, dict):  # 目标下标表达式求值
                        self.expr(t.get("obj"), ptr + f"/targets/{i}/obj")
                        self.expr(t.get("key"), ptr + f"/targets/{i}/key")
                self._bind(step)
            elif tag == "LocalFuncDef":
                self.binds[step.get("name")] = "other"  # 体不扫
            elif tag in ("IfStep", "WhileStep", "RepeatStep", "ForNumStep",
                         "ForInStep", "DoStep", "Block"):
                self._nested(step, ptr)  # 语句级控制流统一走专用路径
            else:
                for k, v in step.items():
                    if isinstance(v, (dict, list)):
                        self.expr(v, f"{ptr}/{escape(k)}")

    def _bind(self, step):
        targets, values = step.get("targets") or [], step.get("values") or []
        for i, t in enumerate(targets):
            v = values[i] if i < len(values) else (
                values[-1] if values else None)
            if isinstance(t, dict) and t.get("node") == "Name":
                self.binds[t["id"]] = "self" if (
                    _is_getid(v) or (self.namespace and isinstance(v, dict)
                                     and v.get("node") == "TableLit")) else "other"
                self._frame.add(t["id"])
            else:
                key, root = _field_key(t)
                if key and key in self.keys \
                        and root_state(root, self.binds, self.keys) == SELF:
                    self.dead.add(key)  # 函数字段被覆写：此后失效


def scan_edges(script):
    """全部引用边 + 动态 callee 计数（闭包体内不计入执行图）。"""
    keys, top, _assigns, params = card_context(script)
    edges, dynamic = [], []
    scanner = _Scanner(keys, top, TOP, edges, dynamic, namespace=True)
    scanner.block(script.get("top_body"), "/top_body")
    top_dead, top_final = set(scanner.dead), dict(scanner.binds)
    for fname, fndef in (script.get("functions") or {}).items():
        sub = _Scanner(keys, top_final, fname, edges, dynamic)
        sub.dead |= top_dead
        sub.binds.update({p: "other" for p in params[fname]})  # 形参遮蔽
        sub.block(fndef.get("body"), f"/functions/{escape(fname)}/body")
    return edges, len(dynamic)
