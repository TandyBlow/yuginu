"""Independent S2 source re-evaluation by positional replay. 零生产导入。

从函数头按 walk 时序（赋值先值后绑/分支合并/循环降级）重放到使用点——
重放止于使用点，天然无未来事件；If/While/Repeat/For 的访问次序与 walk.visit
逐条对应。源分类与链求值见 verify_targets_engine（同规则独立书写）。
"""
from verify_targets_engine import Sources
from verify_targets_mirror import (UNKNOWN_, lit_truth, merge_writes,
                                   pair_names, ptr_index, resolve,
                                   scan_regions)


class _Found(Exception):
    def __init__(self, result):
        self.result = result


def evaluate(script, fname, entries, call_ptr, slot):
    """重放函数至使用点，返回使用点证据视图（与生产行字段同形）。"""
    fndef = script["functions"][fname]
    base = f"/functions/{fname.replace('~', '~0').replace('/', '~1')}/body"
    loops, closures = [], []
    scan_regions(fndef.get("body"), base, loops, closures)
    pairing, id2ptr = {}, {}
    pair_names(fndef.get("body"), pairing)
    ptr_index(script, "", id2ptr)
    replay = _Replay(script, fname, entries, call_ptr, slot, base, loops,
                     closures, pairing, id2ptr, list(fndef.get("params") or []))
    try:
        replay._visit(fndef.get("body"), base, {})
    except _Found as found:
        return found.result
    return None


class _Replay:
    def __init__(self, script, fname, entries, call_ptr, slot, base, loops,
                 closures, pairing, id2ptr, params):
        self._pairing = pairing
        self.src = Sources(script, fname, params, entries, loops, closures,
                           id2ptr)
        self.script, self.call_ptr, self.slot = script, call_ptr, slot

    def _visit(self, block, bptr, bindings):
        if not isinstance(block, dict):
            return set()
        written = set()
        for i, step in enumerate(block.get("body") or []):
            if not isinstance(step, dict):
                continue
            sptr = f"{bptr}/body/{i}"
            if self.call_ptr.startswith(sptr + "/"):
                self._enter(step, sptr, bindings)
            tag = step.get("node")
            if tag in ("LocalAssign", "Assign"):
                vals = step.get("values") or []
                updates = []
                for j, t in enumerate(step.get("targets") or []):
                    if t.get("node") != "Name":
                        continue
                    updates.append((t["id"], self._prov(vals[j], bindings)
                                    if j < len(vals) else UNKNOWN_))
                    written.add(t["id"])
                for n, pv in updates:
                    bindings[n] = pv
            elif tag == "IfStep":
                written |= self._if(step, sptr, bindings)
            elif tag == "DoStep":
                written |= self._visit(step.get("body"), f"{sptr}/body",
                                       bindings)
            elif tag == "WhileStep":
                self._prov(step.get("cond"), bindings)
                written |= self._zero(step.get("body"), f"{sptr}/body",
                                      bindings)
            elif tag == "RepeatStep":
                written |= self._visit(step.get("body"), f"{sptr}/body",
                                       bindings)
                self._prov(step.get("cond"), bindings)
            elif tag == "ForNumStep":
                for k in ("start", "stop", "step"):
                    self._prov(step.get(k), bindings)
                written |= self._zero(step.get("body"), f"{sptr}/body",
                                      bindings)
            elif tag == "ForInStep":
                for e in step.get("iter_exprs") or []:
                    self._prov(e, bindings)
                written |= self._zero(step.get("body"), f"{sptr}/body",
                                      bindings)
        return written

    def _zero(self, body, bptr, bindings):
        child = dict(bindings)
        w = self._visit(body, bptr, child)
        for n in w:
            if n in bindings:
                bindings[n] = UNKNOWN_
        return w

    def _if(self, step, sptr, bindings):
        visited, taken, open_cond = [], False, False
        for j, br in enumerate(step.get("branches") or []):
            if taken:
                break
            lit = lit_truth(br.get("cond"))
            if lit is False:
                continue
            child = dict(bindings)
            w = self._visit(br.get("body"), f"{sptr}/branches/{j}/body",
                            child)
            visited.append((child, w, lit is True and not open_cond))
            if lit is True:
                taken = True
            else:
                open_cond = True
        if not taken:
            if step.get("orelse"):
                child = dict(bindings)
                w = self._visit(step["orelse"], f"{sptr}/orelse", child)
                visited.append((child, w, not visited))
            open_path = not step.get("orelse")
        else:
            open_path = False
        all_w = set()
        for _c, w, _s in visited:
            all_w |= w
        merge_writes(bindings, visited, taken, open_path, all_w)
        return all_w

    def _enter(self, step, sptr, bindings):
        tag = step.get("node")
        if tag == "IfStep":
            for j, br in enumerate(step.get("branches") or []):
                cptr = f"{sptr}/branches/{j}"
                if self.call_ptr.startswith(f"{cptr}/cond"):
                    self._use(bindings)
                self._visit(br.get("body"), f"{cptr}/body", dict(bindings))
            if step.get("orelse") is not None:
                self._visit(step["orelse"], f"{sptr}/orelse",
                            dict(bindings))
        elif tag == "RepeatStep":
            self._visit(step.get("body"), f"{sptr}/body", bindings)
            if self.call_ptr.startswith(f"{sptr}/cond"):
                self._use(bindings)
        elif tag == "WhileStep":
            if self.call_ptr.startswith(f"{sptr}/cond"):
                self._use(bindings)
            self._zero(step.get("body"), f"{sptr}/body", bindings)
        elif tag in ("ForNumStep", "ForInStep"):
            for k in ("start", "stop", "step"):
                if self.call_ptr.startswith(f"{sptr}/{k}"):
                    self._use(bindings)
            if tag == "ForInStep" \
                    and self.call_ptr.startswith(f"{sptr}/iter_exprs"):
                self._use(bindings)
            self._zero(step.get("body"), f"{sptr}/body", dict(bindings))
        self._use(bindings)  # 线性语句：以当前绑定求值

    def _use(self, bindings):
        call = resolve(self.script, self.call_ptr)
        args = call.get("args") or []
        if self.slot >= len(args):
            raise _Found({"missing": True})
        arg = args[self.slot]
        nm = arg.get("id") if isinstance(arg, dict) \
            and arg.get("node") == "Name" else None
        self.src.fresh_mode, self.src.fresh_registry = True, {}
        try:
            d = self.src.classify(arg, bindings,
                                  at_ptr=f"{self.call_ptr}/args/{self.slot}")
        finally:
            self.src.fresh_mode, self.src.fresh_registry = False, None
        raise _Found(self.src._eval(d, nm,
                                    f"{self.call_ptr}/args/{self.slot}"))

    def _prov(self, value, bindings):
        if not isinstance(value, dict):
            return UNKNOWN_
        paired = self._pairing.get(id(value))
        scope = id(bindings)
        at_ptr = self.src.id2ptr.get(id(value))
        d = self.src.classify(value, bindings, name=paired, scope=scope,
                              at_ptr=at_ptr)
        if d is None:
            return UNKNOWN_
        if value.get("node") == "Name" \
                and d.get("kind") not in (None, "unknown"):
            alias = self.src.rec(("alias", id(d), value.get("id")),
                                 kind="alias", base=d, op="alias",
                                 src_name=value.get("id"), events={})
            view = self.src._self_view(alias, at_ptr)
            self.src._record(alias, paired, scope, view, at_ptr)
            return alias
        return d
