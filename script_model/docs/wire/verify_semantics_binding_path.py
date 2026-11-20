"""位置化绑定求值器（零生产导入）——scanner 绑定传播的独立镜像。

求值 (binds, dead) 于函数体内某指针位置：初值=top 终态（flat 预载 +
位置化重放；TableLit 仅顶层=命名空间自声明）+形参遮蔽；块内先值后绑、
后写覆盖（地址/GetID 判定用赋值前语境）；If 兄弟分支拷贝进入、出口按
帧写入名降级（局部函数名不入帧，快照还原即消失）；While/Repeat 条件
晚于体（降级视角）；For 变量遮蔽；dead（函数字段覆写）不快照、跨构造
单调泄漏。仅支持 /functions/{fn}/body 下行；top_body 指针不充当入口。
"""


def _nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from _nodes(child)


def _is_getid(node):
    return isinstance(node, dict) and node.get("node") == "Call" \
        and (node.get("callee") or {}).get("node") == "Name" \
        and node["callee"].get("id") == "GetID"


def _field_key(node):
    if isinstance(node, dict) and node.get("node") == "Field" \
            and (node.get("obj") or {}).get("node") == "Name":
        return node["obj"]["id"] + "." + str(node.get("name")), \
            node["obj"]["id"]
    return None, None


def _self_value(value, namespace, binds):
    return _is_getid(value) and "GetID" not in binds \
        or (namespace and isinstance(value, dict)
            and value.get("node") == "TableLit")


def _flat_binds(body, namespace_top):
    """flat 预载（flat_binds 镜像）：文档序终值，闭包体内写入并入。"""
    binds = {}
    for n in _nodes(body or {}):
        tag = n.get("node")
        if tag in ("LocalAssign", "Assign"):
            tgts, vals = n.get("targets") or [], n.get("values") or []
            for i, t in enumerate(tgts):
                if isinstance(t, dict) and t.get("node") == "Name":
                    v = vals[i] if i < len(vals) else (
                        vals[-1] if vals else None)
                    binds[t["id"]] = "self" if _self_value(
                        v, namespace_top, binds) else "other"
        elif tag == "LocalFuncDef":
            binds[n.get("name")] = "other"
        elif tag == "ForNumStep":
            binds[n.get("var")] = "other"
        elif tag == "ForInStep":
            binds.update({t: "other" for t in n.get("targets") or []})
    return binds


class _PathBinding:
    """按指针下行求值 (binds, dead)；不在函数体内 → state=None。"""

    def __init__(self, script, ptr):
        self.script, self.ptr = script, ptr
        self.keys = set(script.get("functions") or {})
        self.roots = {k.split(".")[0] for k in self.keys if "." in k}
        segs = ptr.split("/")
        fn = segs[2].replace("~1", "/").replace("~0", "~") \
            if len(segs) > 2 else ""
        fndef = (script.get("functions") or {}).get(fn)
        if fndef is None or len(segs) < 5 or segs[1] != "functions" \
                or segs[3] != "body":
            self.state = None
            return
        st = {"binds": _flat_binds(script.get("top_body"), True),
              "dead": set(), "frame": set()}
        self.namespace = True  # 顶层 TableLit=命名空间自声明
        self._run_block(script.get("top_body"), st)
        st["binds"] = dict(st["binds"])
        st["binds"].update({p: "other" for p in fndef.get("params") or []})
        self.namespace = False
        self.state = st
        self._descend(fndef.get("body"), segs[4:], st)

    def root_self(self, root, binds):
        if root in binds:
            return binds[root] == "self"
        return root in self.roots

    def _descend(self, block, segs, st):
        body = (block or {}).get("body") or []
        if len(segs) >= 2 and segs[0] == "body" and segs[1].isdigit() \
                and int(segs[1]) < len(body):
            for s in body[:int(segs[1])]:
                if isinstance(s, dict):
                    self._run_stmt(s, st)
            if isinstance(body[int(segs[1])], dict):
                self._descend_stmt(body[int(segs[1])], segs[2:], st)

    def _descend_stmt(self, s, rest, st):
        if not rest:
            return
        tag, head = s.get("node"), rest[0]
        if head == "branches" and tag == "IfStep":
            self._into_branches(s, rest, st)
        elif head == "orelse" and tag == "IfStep":
            for br in s.get("branches") or []:
                self._scoped(st, lambda br=br:
                             self._run_block(br.get("body"), st))
            self._descend(s.get("orelse"), rest[1:], st)
        elif head == "cond" and tag in ("WhileStep", "RepeatStep"):
            self._scoped(st, lambda: self._run_block(s.get("body"), st))
        elif head == "body" and tag in ("WhileStep", "RepeatStep", "DoStep",
                                        "ForNumStep", "ForInStep", "Block"):
            if tag == "ForNumStep":
                st["binds"][s.get("var")] = "other"
            elif tag == "ForInStep":
                st["binds"].update({t: "other"
                                    for t in s.get("targets") or []})
            self._descend(s if tag == "Block" else s.get("body"),
                          rest[1:], st)
        # 其余（expr/values/targets/args/callee/obj/key/cond(If 分支)/
        # start/stop/step/iter_exprs）= 表达式位：语句内先值后绑，无绑定变化

    def _into_branches(self, s, rest, st):
        branches = s.get("branches") or []
        if len(rest) > 1 and rest[1].isdigit() and int(rest[1]) < len(branches):
            j = int(rest[1])
            for br in branches[:j]:
                self._scoped(st, lambda br=br:
                             self._run_block(br.get("body"), st))
            if len(rest) == 2 or rest[2] == "cond":
                return  # 分支条件：分支快照后、体前求值
            if rest[2] == "body":
                self._descend(branches[j].get("body"), rest[3:], st)

    def _scoped(self, st, run):
        """拷贝进入/出口降级：写过的名出构造降 other；dead 不还原。"""
        snap_binds, snap_frame = dict(st["binds"]), st["frame"]
        st["frame"] = set()
        run()
        written, st["frame"] = st["frame"], snap_frame
        st["binds"] = snap_binds
        for n in written:
            st["binds"][n] = "other"
        snap_frame |= written

    def _run_block(self, block, st):
        for s in (block or {}).get("body") or []:
            if isinstance(s, dict):
                self._run_stmt(s, st)

    def _run_stmt(self, s, st):
        tag = s.get("node")
        if tag in ("LocalAssign", "Assign"):
            self._bind(s, st)
        elif tag == "LocalFuncDef":
            st["binds"][s.get("name")] = "other"  # 体不扫、名不入帧
        elif tag == "IfStep":
            for br in s.get("branches") or []:
                self._scoped(st, lambda br=br:
                             self._run_block(br.get("body"), st))
            if s.get("orelse") is not None:
                self._scoped(st, lambda: self._run_block(s["orelse"], st))
        elif tag in ("WhileStep", "RepeatStep", "DoStep"):
            self._scoped(st, lambda: self._run_block(s.get("body"), st))
        elif tag == "ForNumStep":
            def num():
                st["binds"][s.get("var")] = "other"
                st["frame"].add(s.get("var"))
                self._run_block(s.get("body"), st)
            self._scoped(st, num)
        elif tag == "ForInStep":
            def fin():
                st["binds"].update({t: "other"
                                    for t in s.get("targets") or []})
                st["frame"].update(s.get("targets") or [])
                self._run_block(s.get("body"), st)
            self._scoped(st, fin)
        elif tag == "Block":
            self._run_block(s, st)  # 平 Block 线性：体内绑定如实外泄

    def _bind(self, s, st):
        targets, values = s.get("targets") or [], s.get("values") or []
        pre = dict(st["binds"])  # 先求值后写：地址/GetID 判定用赋值前语境
        for i, t in enumerate(targets):
            v = values[i] if i < len(values) else (
                values[-1] if values else None)
            if isinstance(t, dict) and t.get("node") == "Name":
                st["binds"][t["id"]] = "self" if _self_value(
                    v, self.namespace, pre) else "other"
                st["frame"].add(t["id"])
            else:
                key, root = _field_key(t)
                if key and key in self.keys and self.root_self(root, pre):
                    st["dead"].add(key)  # 函数字段被覆写：此后失效
