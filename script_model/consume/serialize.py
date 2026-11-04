"""派生值的可审计表示：出处、实参、闭包捕获与快照，避免环境环。"""
from .values import (Builtin, CardRef, EffectInstance, FunctionValue, GroupRef,
                     PendingValue, ScriptTable, SymbolicConst, Value)


def plain(v, seen=None):
    seen = set() if seen is None else seen
    if v is None or type(v) in (str, bool, int, float):
        return v
    if isinstance(v, EffectInstance):
        return {"$effect": v.id}
    if isinstance(v, SymbolicConst):
        return {"$const": v.name, "value": v.value}
    if isinstance(v, Builtin):
        return {"$builtin": v.name}
    if isinstance(v, CardRef):
        return {"$card": v.card_id}
    if isinstance(v, ScriptTable):
        return {"$table": v.name, "path": v.path}
    if isinstance(v, GroupRef):
        return {"$group": v.gid}
    if id(v) in seen:
        return {"$ref": getattr(v, "name", getattr(v, "KIND", "value"))}
    seen = seen | {id(v)}
    sub = lambda x: plain(x, seen)
    if isinstance(v, PendingValue):
        return sub(v.to_json())
    if isinstance(v, FunctionValue):
        capture, env = {}, v.capture
        # 只导出局部作用域；全局自表通过 path/name 定位，不递归整个函数库。
        while hasattr(env, "vars") and env.parent is not None:
            for k, value in env.vars.items():
                if k not in capture:
                    capture[k] = sub(value)
            env = env.parent
        return {"$fn": v.name, "path": v.path, "fn": v.fn_key,
                "site": v.site.to_json() if hasattr(v, "site") else None,
                "params": v.params, "capture": capture}
    if hasattr(v, "definition"):
        return {"$helper": v.name, "path": v.path, "key": v.key,
                "sha256": v.sha, "span": v.definition_line}
    if hasattr(v, "array"):
        return {"array": sub(v.array),
                "entries": [[sub(k), sub(x)] for k, x in v.hash_.items()]}
    if isinstance(v, dict):
        return {str(k): sub(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [sub(x) for x in v]
    if isinstance(v, Value):
        return {"$kind": v.KIND}
    raise TypeError(f"unsupported trace value: {type(v).__name__}")
