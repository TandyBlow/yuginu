"""Receiver provenance lattice (v1): NATIVE / UNKNOWN, deliberately under-approximate.
判据：Duel.X(X∉协议/边界集)、NATIVE_RETURN 白名单静态调用（math.max/min 按
实参来源、GetLabelObject/GetMetaTable 类 Call/Invoke 统一降级）返回值与
effects.handlers 形参为 NATIVE；NATIVE 接收者的 Invoke 闭包传播。
数据流欠近似：直线序 env；赋值同帧求值统一写入、逐位配对、缺位末值展开、仅
Name 绑 env；构造出口/循环体/条件快照按体写入名降级；FuncLit 定义点降级其
体写入名并入闭包写入集，用户调用点对整集再降级。
残余（不建模）：闭包经引擎回调在源码语句间触发改写——非源码直线序，结构组不证明运行时。
"""
from .summon_structure import (BUILTINS, ENGINES, LOOPS, child_blocks, escape,
                               nodes as walk_nodes)

DOWNGRADE = {"GetLabelObject", "GetMetaTable"}
# 返回值证明白名单，独立于 blockers 调用白名单；table.remove/unpack 返回表元素（可为用户对象）
NATIVE_RETURN = ENGINES - {"table"}


def value_class(e, env):
    """表达式求值格：native / user / unknown（unknown 含 Field/DynIndex）。"""
    if not isinstance(e, dict): return "unknown"
    tag = e.get("node")
    if tag == "Name":
        return env.get(e.get("id"), "unknown")
    if tag in ("Lit", "ConstRef"): return "native"
    if tag == "Paren":
        return value_class(e.get("expr"), env)
    if tag == "Call":
        callee = e.get("callee") or {}
        obj = callee.get("obj") or {}
        if callee.get("node") == "Field" and obj.get("node") == "Name":
            if callee.get("name") in DOWNGRADE:
                return "unknown"  # Call/Invoke 统一降级（可返回任意存值）
            if obj.get("id") in NATIVE_RETURN:
                if obj.get("id") != "math" or callee.get("name") not in (
                        "max", "min") or all(value_class(a, env) == "native"
                                             for a in e.get("args") or []):
                    return "native"
                return "unknown"  # math.max/min 单实参原样返回该值
            if obj.get("id") in ENGINES:
                return "unknown"  # ENGINES 但返回来源不可证（table.*）
        return "user"
    if tag == "Invoke":
        inner = value_class(e.get("obj"), env)
        if inner == "native" and e.get("method") not in DOWNGRADE:
            return "native"
        return "user" if inner == "user" else "unknown"
    return "unknown"


def invoke_site(e, env):
    """Invoke 站点分类（账目三格）；降级方法不影响本站点、只影响其值。"""
    inner = value_class(e.get("obj"), env)
    return ("passed_native" if inner == "native" else
            "blocked_user_value" if inner == "user" else "blocked_unprovable")


def build_env(script, refs):
    """函数级语句指针 → 该语句执行前 env 快照；只存含 Invoke 的语句。"""
    snapshots = {}
    for fname, fndef in (script.get("functions") or {}).items():
        env = {p: "native" for p in fndef.get("params") or []} \
            if fname in refs else {}
        _walk_block(f"/functions/{escape(fname)}/body", fndef.get("body"),
                    env, snapshots, set())
    return snapshots


def step_invoke_classes(step, base, snapshots):
    """步骤子树全部 Invoke 按「所在语句执行前 env」分类——复合语句不共用
    父快照；分支/循环条件属循环语句自身，其快照已按构造语义预降级。"""
    classes = [invoke_site(e, snapshots.get(stmt_base, {}))
               for stmt_base, invokes in _iter_invoke_stmts(step, base)
               for e in invokes]
    return classes


def _iter_invoke_stmts(step, base):
    nested = {id(b) for _p, b, _k in child_blocks(step, base)}
    own = []

    def collect(n):
        if isinstance(n, list):
            for v in n:
                collect(v)
        elif isinstance(n, dict):
            if id(n) not in nested:
                if n.get("node") == "Invoke":
                    own.append(n)
                for v in n.values():
                    collect(v)

    collect(step)
    yield base, own
    for ptr, body, _k in child_blocks(step, base):
        if isinstance(body, dict):
            for i, st in enumerate(body.get("body") or []):
                if isinstance(st, dict):
                    yield from _iter_invoke_stmts(st, f"{ptr}/body/{i}")


def _walk_block(root, block, env, snapshots, closure_writes):
    """遍历并返回块内（含子块）被写入的名字；构造出口处降级外层绑定。"""
    written = set()
    if not isinstance(block, dict):
        return written
    for i, step in enumerate(block.get("body") or []):
        if not isinstance(step, dict):
            continue
        base = f"{root}/body/{i}"
        invokes = user_call = False
        for _p, n in walk_nodes(step, ""):
            tag_n = n.get("node")
            if tag_n == "Invoke":
                invokes = True
            elif tag_n == "FuncLit":
                names = _written_names(n.get("body"))
                closure_writes |= names
                written |= names
                env.update(dict.fromkeys(names, "unknown"))  # 定义点即潜在改写
            elif tag_n == "Call":
                callee = n.get("callee") or {}
                obj = callee.get("obj") or {}
                provable = ((callee.get("node") == "Field"
                             and obj.get("node") == "Name"
                             and obj.get("id") in ENGINES)
                            or (callee.get("node") == "Name"
                                and callee.get("id") in BUILTINS))
                user_call = user_call or not provable
        if invokes:
            snap = dict(env)
            if step.get("node") in ("WhileStep", "RepeatStep"):
                snap.update(dict.fromkeys(_written_names(step.get("body")),
                                          "unknown"))  # 条件跨迭代/repeat 晚于体
            snapshots[base] = snap
        if user_call:
            written |= closure_writes
            env.update(dict.fromkeys(closure_writes, "unknown"))
        tag = step.get("node")
        if tag in ("LocalAssign", "Assign"):
            _bind(step, env)
            written |= _targets(step)
        elif tag == "LocalFuncDef":
            env[step.get("name")] = "unknown"
            written.add(step.get("name"))
        for child, body, kind in child_blocks(step, base):
            child_env = dict(env)
            if kind == "ForInStep":
                child_env.update({t: "unknown"
                                  for t in step.get("targets") or []})
            elif kind == "ForNumStep":
                child_env[step.get("var")] = "unknown"
            if kind in LOOPS:  # 后续迭代可见前次写入
                child_env.update({n: "unknown"
                                  for n in _written_names(body)})
            body_written = _walk_block(child, body, child_env, snapshots,
                                       closure_writes)
            for n in body_written:
                env[n] = "unknown"  # 可能已改写：出构造不保留旧类别
                written.add(n)
    return written


def _targets(step):
    """该语句绑定的 env 名字（仅 Name 目标；其余目标无 env 可绑）。"""
    return {t.get("id") if isinstance(t, dict) else t
            for t in step.get("targets") or [] if not isinstance(t, dict)
            or t.get("node") == "Name"}


def _written_names(node):
    """子树内全部被绑定/赋值的名字（含嵌套函数体与循环变量，保守）。"""
    out = set()
    if isinstance(node, list):
        for v in node:
            out |= _written_names(v)
    elif isinstance(node, dict):
        tag = node.get("node")
        if tag in ("LocalAssign", "Assign"):
            out |= _targets(node)
        elif tag == "LocalFuncDef":
            out.add(node.get("name"))
        elif tag == "ForInStep":
            out.update(node.get("targets") or [])
        elif tag == "ForNumStep":
            out.add(node.get("var"))
        for v in node.values():
            out |= _written_names(v)
    return out


def _bind(step, env):
    """同时赋值：右值按同一份赋值前 env 全量求值后统一写入；逐位配对、缺位末值展开。"""
    values, targets = step.get("values") or [], step.get("targets") or []
    classes = [value_class(values[min(i, len(values) - 1)], env)
               if values else "unknown" for i in range(len(targets))]
    for t, cls in zip(targets, classes):
        if isinstance(t, dict) and t.get("node") == "Name":
            env[t["id"]] = cls
        elif isinstance(t, str):
            env[t] = cls
