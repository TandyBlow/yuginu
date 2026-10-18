# -*- coding: utf-8 -*-
"""expr — V2 表达式节点（含义层的求值表达）。

- Lit 只承载字面量；引擎/库常量一律 ConstRef 记符号名（取值待依赖确认，
  不在含义层写死数值，避免引擎版本漂移）；
- Name.id 允许点路径（Card.GetLevel）；
- Call.callee 是任意表达式——静态可见的间接调用（如 aux.NecroValleyFilter()(tc)）
  由此表达，目标绑定属运行时（<complex> 268 处的边界裁决，见 spec §8）；
- Invoke 是方法调用 obj:method(args)；Field 是字段访问 obj.name；
- rt_det 已上移基类（Invoke/Call 的结果同样可为运行时值）。
"""
from .base import EXPR, Node, node


@node
class Lit(Node):
    value: object  # JSON 原生值：int/float/str/bool/None


@node
class ConstRef(Node):
    name: str  # 引擎/常量符号名，如 CATEGORY_DESTROY、LOCATION_HAND


@node
class Name(Node):
    id: str  # 标识符，允许点路径（Card.GetLevel、aux.Stringid）


@node
class Field(Node):
    obj: object  # expr
    name: str    # 字段名（含 tc.mat_filter 等动态字段）


@node
class DynIndex(Node):
    obj: object  # expr
    key: object  # expr（动态键 a[expr]）


@node
class Invoke(Node):
    obj: object    # expr（接收者）
    method: str    # 方法名
    args: list     # [expr]


@node
class Call(Node):
    callee: object  # expr（可为任意求值产物——间接调用边界）
    args: list      # [expr]


@node
class FuncLit(Node):
    params: list   # [str]
    body: object   # Block
    varargs: bool = False


@node
class BinOp(Node):
    op: str      # + - * / % .. == ~= < <= > >= and or ^ //
    lhs: object  # expr
    rhs: object  # expr


@node
class UnOp(Node):
    op: str       # not - # (取长)
    operand: object  # expr


@node
class Vararg(Node):
    pass  # 表达式位置的 ...


@node
class TablePair(Node):
    key: object    # expr（[k]= 形式；name=v 的键为 Lit 字符串）
    value: object  # expr


@node
class TableLit(Node):
    items: list = None  # [expr] 数组部
    pairs: list = None  # [TablePair] 键值部


EXPR_CLASSES = (Lit, ConstRef, Name, Field, DynIndex, Invoke, Call, FuncLit,
                BinOp, UnOp, Vararg, TablePair, TableLit)
# TablePair 是 TableLit 的部件，不是独立表达式——不进 EXPR 组
EXPR.extend(c.__name__ for c in EXPR_CLASSES if c is not TablePair)

for _c in EXPR_CLASSES:
    _c.SCHEMA = {
        "value": "any", "name": "str", "id": "str",
        "obj": "expr", "key": "expr", "method": "str", "args": ["expr"],
        "callee": "expr",
        "params": ["str"], "varargs": "bool", "body": "node:Block",
        "op": "str", "lhs": "expr", "rhs": "expr", "operand": "expr",
        "items": ["expr"], "pairs": ["node:TablePair"],
    }
TablePair.SCHEMA = {"key": "expr", "value": "expr"}
