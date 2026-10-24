"""Independent v6 receiver-provenance mirror: same criteria, independently written.

生产代码零导入：NATIVE_RETURN/DOWNGRADE/闭包集/构造出口与循环降级/While·Repeat
条件快照预降级/位置配对绑定全部独立重实现，供核验器判定组跨度内接收者可证性。"""
EXITS = {"ReturnStep", "BreakStep", "GotoStep", "LabelStep", "FuncLit", "LocalFuncDef"}
ENGINES = {"Duel", "Card", "Group", "Effect", "Debug", "math", "string", "table", "bit", "bit32"}
BUILTINS = {"pairs", "ipairs", "next", "type", "tonumber", "tostring", "select", "unpack"}
LOOPS = {"WhileStep", "RepeatStep", "ForNumStep", "ForInStep"}
NATIVE_RETURN = ENGINES - {"table"}
DOWNGRADE = {"GetLabelObject", "GetMetaTable"}


def esc(key):
    return key.replace("~", "~0").replace("/", "~1")


def walk(value, pointer=""):
    if isinstance(value, dict):
        yield pointer, value
        for key, child in value.items():
            yield from walk(child, pointer + "/" + esc(key))
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from walk(child, pointer + "/" + str(i))


def value_class(e, env):
    if not isinstance(e, dict):
        return "unknown"
    tag = e.get("node")
    if tag == "Name":
        return env.get(e.get("id"), "unknown")
    if tag in ("Lit", "ConstRef"):
        return "native"
    if tag == "Paren":
        return value_class(e.get("expr"), env)
    if tag == "Call":
        callee = e.get("callee") or {}
        obj = callee.get("obj") or {}
        if callee.get("node") == "Field" and obj.get("node") == "Name":
            if callee.get("name") in DOWNGRADE:
                return "unknown"
            if obj.get("id") in NATIVE_RETURN:
                if obj.get("id") != "math" or callee.get("name") not in (
                        "max", "min") or all(value_class(a, env) == "native"
                                             for a in e.get("args") or []):
                    return "native"
                return "unknown"
            if obj.get("id") in ENGINES:
                return "unknown"
        return "user"
    if tag == "Invoke":
        inner = value_class(e.get("obj"), env)
        if inner == "native" and e.get("method") not in DOWNGRADE:
            return "native"
        return "user" if inner == "user" else "unknown"
    return "unknown"


def invoke_native(e, env):
    return value_class(e.get("obj"), env) == "native"


def bound_names(node):
    out = set()
    if isinstance(node, list):
        for v in node:
            out |= bound_names(v)
    elif isinstance(node, dict):
        tag = node.get("node")
        if tag in ("LocalAssign", "Assign"):
            for t in node.get("targets") or []:
                if isinstance(t, dict) and t.get("node") == "Name":
                    out.add(t.get("id"))
                elif isinstance(t, str):
                    out.add(t)
        elif tag == "LocalFuncDef":
            out.add(node.get("name"))
        elif tag == "ForNumStep":
            out.add(node.get("var"))
        elif tag == "ForInStep":
            out.update(node.get("targets") or [])
        for v in node.values():
            out |= bound_names(v)
    return out


def child_blocks(step, pointer):
    tag = step.get("node")
    if tag == "IfStep":
        for i, br in enumerate(step.get("branches") or []):
            yield pointer + f"/branches/{i}/body", br.get("body")
        if step.get("orelse") is not None:
            yield pointer + "/orelse", step.get("orelse")
    elif tag in LOOPS or tag == "DoStep":
        yield pointer + "/body", step.get("body")


def build_envs(script, handler_fns):
    """独立快照构建（与生产同判据、独立代码）：直线序 env、位置配对绑定、
    构造出口降级、循环体预降级、While/Repeat 条件快照预降级、FuncLit 定义
    点降级并入闭包写入集、用户调用点对闭包集再降级。"""
    snaps = {}

    def block(ptr, blk, env, closures):
        written = set()
        if not isinstance(blk, dict):
            return written
        for i, step in enumerate(blk.get("body") or []):
            if not isinstance(step, dict):
                continue
            base = f"{ptr}/body/{i}"
            own = []
            for _p, n in walk(step):
                tag = n.get("node")
                if tag == "Invoke":
                    own.append(n)
                elif tag == "FuncLit":
                    names = bound_names(n.get("body"))
                    closures |= names
                    written |= names
                    env.update({x: "unknown" for x in names})
                elif tag == "Call":
                    callee = n.get("callee") or {}
                    obj = callee.get("obj") or {}
                    traceable = ((callee.get("node") == "Field"
                                  and obj.get("node") == "Name"
                                  and obj.get("id") in ENGINES)
                                 or (callee.get("node") == "Name"
                                     and callee.get("id") in BUILTINS))
                    if not traceable:
                        written |= closures
                        env.update({x: "unknown" for x in closures})
            if own:
                snap = dict(env)
                if step.get("node") in ("WhileStep", "RepeatStep"):
                    snap.update({x: "unknown"
                                 for x in bound_names(step.get("body"))})
                snaps[base] = snap
            tag = step.get("node")
            if tag in ("LocalAssign", "Assign"):
                targets = step.get("targets") or []
                values = step.get("values") or []
                classes = [value_class(values[min(i, len(values) - 1)], env)
                           if values else "unknown"
                           for i in range(len(targets))]
                for t, cls in zip(targets, classes):
                    if isinstance(t, dict) and t.get("node") == "Name":
                        env[t["id"]] = cls
                    elif isinstance(t, str):
                        env[t] = cls
                written |= {t.get("id") if isinstance(t, dict) else t
                            for t in targets
                            if not isinstance(t, dict)
                            or t.get("node") == "Name"}
            elif tag == "LocalFuncDef":
                env[step.get("name")] = "unknown"
                written.add(step.get("name"))
            for child, body in child_blocks(step, base):
                child_env = dict(env)
                if tag == "ForInStep":
                    child_env.update({x: "unknown"
                                      for x in step.get("targets") or []})
                elif tag == "ForNumStep":
                    child_env[step.get("var")] = "unknown"
                if tag in LOOPS:
                    child_env.update({x: "unknown"
                                      for x in bound_names(body)})
                got = block(child, body, child_env, closures)
                written |= got
                env.update({x: "unknown" for x in got})
        return written

    for fname, fndef in script["functions"].items():
        env = {p: "native" for p in fndef.get("params") or []} \
            if fname in handler_fns else {}
        block(f"/functions/{esc(fname)}/body", fndef.get("body"), env, set())
    return snaps


