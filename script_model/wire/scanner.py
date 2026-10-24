# -*- coding: utf-8 -*-
"""wire.scanner — 位置化引用扫描：绑定按源码位置求值（先值后绑、
后写覆盖），闭包/局部函数体不成边，函数字段覆写自该点失效。"""
from .references import (SELF, SHADOWED, TOP, _api, _field_key, _is_getid,
                         card_context, root_state)
from .walk import escape


class _Scanner:
    """按语句位置扫描一个函数体：维护 binds/dead，产边与动态计数。"""

    def __init__(self, keys, top, fname, edges, dynamic):
        self.keys, self.top, self.fname = keys, top, fname
        self.binds, self.dead = dict(top), set()
        self.edges, self.dynamic = edges, dynamic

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
            for i, a in enumerate(node.get("args") or []):
                self._value(a, f"{ptr}/args/{i}", _api(callee), i, None)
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

    def _nested(self, node, ptr):
        """嵌套语句/块：按语句路径处理（绑定按位置生效，块内同名保守）。"""
        tag = node.get("node")
        if tag == "IfStep":
            for j, br in enumerate(node.get("branches") or []):
                self.expr(br.get("cond"), f"{ptr}/branches/{j}/cond")
                self.block(br.get("body"), f"{ptr}/branches/{j}/body")
            if node.get("orelse") is not None:
                self.block(node["orelse"], ptr + "/orelse")
        elif tag in ("WhileStep", "RepeatStep"):
            self.expr(node.get("cond"), ptr + "/cond")
            self.block(node.get("body"), ptr + "/body")
        elif tag == "ForNumStep":
            for k in ("start", "stop", "step"):
                self.expr(node.get(k), f"{ptr}/{k}")
            self.binds[node.get("var")] = "other"
            self.block(node.get("body"), ptr + "/body")
        elif tag == "ForInStep":
            self.expr(node.get("iter_exprs"), ptr + "/iter_exprs")
            self.binds.update({t: "other" for t in node.get("targets") or []})
            self.block(node.get("body"), ptr + "/body")
        else:
            self.block(node, ptr)

    def block(self, block, base):
        for i, step in enumerate((block or {}).get("body") or []):
            if not isinstance(step, dict):
                continue
            ptr = f"{base}/body/{i}"
            tag = step.get("node")
            if tag in ("LocalAssign", "Assign"):
                for k in ("values",):
                    if step.get(k) is not None:
                        self.expr(step[k], f"{ptr}/{escape(k)}")
                for t in step.get("targets") or []:  # 目标下标表达式求值
                    if isinstance(t, dict):
                        self.expr(t.get("obj"), ptr + "/targets/x")
                        self.expr(t.get("key"), ptr + "/targets/x")
                self._bind(step)
            elif tag == "LocalFuncDef":
                self.binds[step.get("name")] = "other"  # 体不扫
            else:
                for k, v in step.items():
                    if k == "body":
                        self.block(v, ptr + "/body")
                    elif isinstance(v, (dict, list)):
                        self.expr(v, f"{ptr}/{escape(k)}")

    def _bind(self, step):
        targets, values = step.get("targets") or [], step.get("values") or []
        for i, t in enumerate(targets):
            v = values[i] if i < len(values) else (
                values[-1] if values else None)
            if isinstance(t, dict) and t.get("node") == "Name":
                self.binds[t["id"]] = "self" if _is_getid(v) else "other"
            else:
                key, root = _field_key(t)
                if key and key in self.keys \
                        and root_state(root, self.binds, self.keys) == SELF:
                    self.dead.add(key)  # 函数字段被覆写：此后失效


def scan_edges(script):
    """全部引用边 + 动态 callee 计数（闭包体内不计入执行图）。"""
    keys, top, _assigns, params = card_context(script)
    edges, dynamic = [], []
    scanner = _Scanner(keys, top, TOP, edges, dynamic)
    scanner.block(script.get("top_body"), "/top_body")
    top_dead, top_final = set(scanner.dead), dict(scanner.binds)
    for fname, fndef in (script.get("functions") or {}).items():
        sub = _Scanner(keys, top_final, fname, edges, dynamic)
        sub.dead |= top_dead
        sub.binds.update({p: "other" for p in params[fname]})  # 形参遮蔽
        sub.block(fndef.get("body"), f"/functions/{escape(fname)}/body")
    return edges, len(dynamic)
