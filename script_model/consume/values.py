# -*- coding: utf-8 -*-
"""consume.values — ④消费层值模型：效果实例、克隆快照、待求值与函数引用。

- EffectInstance 是消费执行产生的派生对象，与原输入 JSON 分离；站点
  (path, fn, span, var) 与父克隆可溯源；不回填③记录。
- 克隆在克隆时点取源「有效状态」快照（槽位+处理函数+标签引用），引用槽保持
  对象身份不深拷贝；自身 Set* 只写自身，不回写源或兄弟克隆（契约 §3）。
- PendingValue 是交给适配器的待求值运行时值：逐次求值生成新实例，按调用
  上下文隔离、不复用缓存（R3）；derived=True 标记 clone 继承/helper 展开
  的派生值，不计入原输入 rt_det 基线（R4）。
"""
import itertools


class Site:
    """溯源站点：脚本路径、函数、span、目标变量（var 可为 None）。"""

    def __init__(self, path, fn, span=None, var=None):
        self.path, self.fn, self.span, self.var = path, fn, span, var

    def to_json(self):
        d = {"path": self.path, "fn": self.fn}
        if self.span is not None:
            d["span"] = self.span
        if self.var is not None:
            d["var"] = self.var
        return d


_IDS = itertools.count(1)


class Value:
    KIND = "value"


class PendingValue(Value):
    """待求值：保留节点位置、表达式与调用上下文，不伪造确定值。"""

    KIND = "pending"

    def __init__(self, expr, site, note="", derived=False, context=None):
        self.expr, self.site, self.note = expr, site, note
        self.derived = derived  # clone 继承/helper 展开的派生表达式（R4）
        self.context = context

    def to_json(self):
        return {"kind": self.KIND, "expr": self.expr, "site": self.site.to_json(),
                "note": self.note, "derived": self.derived,
                "context": self.context}


class SymbolicConst(Value):
    """ConstRef：常量符号名，取值由引擎注入，含义层不写死数值。"""

    KIND = "const"

    def __init__(self, name, value=None):
        self.name, self.value = name, value


class Builtin(Value):
    """引擎/基础命名空间（Card/Duel/Effect/Group…）或其函数引用；
    调用产生待求值（引擎状态），不猜测返回值。"""

    KIND = "builtin"

    def __init__(self, name):
        self.name = name


class CardRef(Value):
    KIND = "card"

    def __init__(self, card_id):
        self.card_id = card_id


class FunctionValue(Value):
    """函数引用：命名函数（脚本内）或 FuncLit 闭包（capture=定义时环境）。"""

    KIND = "function"

    def __init__(self, name, params, body, capture=None, path="", fn_key=""):
        self.name, self.params, self.body = name, params, body
        self.capture = capture or {}  # 闭包环境（逐次调用不串用，L15）
        self.path, self.fn_key = path, fn_key


class ScriptTable(Value):
    """脚本自表（self_table/GetID 返回）：字段读按 functions 键前缀解析，
    写入记字段台账。"""

    KIND = "table"

    def __init__(self, name, functions=None, path=""):
        self.name, self.functions, self.path = name, functions or {}, path
        self.fields = {}

    def fn(self, field):
        return self.functions.get(f"{self.name}.{field}")


class AuxTable(Value):
    """aux/Auxiliary 命名空间：字段读解析公共库函数定义（支持与否由注册表
    决定，找到定义不等于已支持，L14）。"""

    KIND = "aux"

    def __init__(self, registry):
        self.registry = registry

    def fn(self, field):
        return self.registry.entry(field)


class GroupRef(Value):
    KIND = "group"

    def __init__(self, gid):
        self.gid = gid


def _slot_list(state, key):
    v = state.get(key)
    return v if isinstance(v, list) else ([] if v is None else [v])


class EffectInstance:
    """消费层效果实例：快照（克隆时点继承）⊕ 自身动作 = 有效状态。

    动作史（own）按执行序保留不合并；有效槽位取后写覆盖；handlers/labels
    继承有效状态后再派生，不因自身为空丢继承槽位（契约 §3）。"""

    def __init__(self, site, origin, card=None, parent=None, path_cond=None):
        self.id = f"#{next(_IDS)}"
        self.site, self.origin, self.card = site, origin, card
        self.parent = parent  # 克隆源实例（克隆时点锁定）
        self.snapshot = parent.effective_state() if parent else {}
        self.own = []  # [(set, args, span)] 自身动作史（含 Set*/注册）
        self.registrations = []
        self.path_cond = path_cond  # 路径条件（分支/源不可求值时的待解析标记）

    def apply(self, set_name, args, span):
        self.own.append((set_name, list(args), span))

    def effective_state(self):
        """有效状态=快照⊕自身动作（后写覆盖；快照引用保持身份）。"""
        state = dict(self.snapshot)
        for set_name, args, _span in self.own:
            state[set_name] = args
        return state

    def effective(self, set_name):
        args = self.effective_state().get(set_name)
        return args[-1] if args else None

    def inherited(self, set_name):
        """克隆继承来源的槽位值（derived 标记，R4：不并入原输入基线）。"""
        if self.parent is None or set_name in {s for s, _a, _sp in self.own}:
            return None
        return self.snapshot.get(set_name)

    def handler_map(self):
        """有效处理函数槽位：{role: value}。Condition 等保持函数引用，
        不当场执行（L1：不因 Condition 可能返回 false 当空效果）。"""
        state = self.effective_state()
        return {k[3:].lower(): v[-1] for k, v in state.items()
                if k.startswith("Set") and k[3:] in _HANDLER_ROLES and v}

    def to_json(self):
        from .serialize import plain
        return {"id": self.id, "origin": self.origin, "site": self.site.to_json(),
                "card": getattr(self.card, "card_id", None),
                "parent": self.parent.id if self.parent else None,
                "own": [{"set": s, "args": plain(a), "span": sp}
                        for s, a, sp in self.own],
                "registrations": self.registrations,
                "path_cond": self.path_cond,
                "snapshot": plain(self.snapshot),
                "effective": plain(self.effective_state()),
                "handlers": plain(self.handler_map())}


_HANDLER_ROLES = {"Condition", "Cost", "Target", "Operation", "Value",
                  "Procedure"}
