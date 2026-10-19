# -*- coding: utf-8 -*-
"""expr — V2 表达式节点（含义层的求值表达）。

- Lit 只承载字面量；引擎/库常量一律 ConstRef 记符号名（取值待依赖确认，
  不在含义层写死数值，避免引擎版本漂移）；
- Name.id 允许点路径（Card.GetLevel）；
- Call.callee 是任意表达式——静态可见的间接调用（如 aux.NecroValleyFilter()(tc)）
  由此表达，目标绑定属运行时（<complex> 268 处的边界裁决，见 spec §8）；
- Invoke 是方法调用 obj:method(args)；Field 是字段访问 obj.name；
- **多值调整三规则**（Lua 手册 §3.4.9/3.4.6，二轮评审补）：
  ① Call/Invoke 实参列表末位表达式展开多值，其余位置单值截断；
  ② Paren 节点=`(exp)` 单值调整——`f((g()))` 与 `f(g())` 由此区分；
  ③ TableLit.entries 源序保真：**末位 entry 且 key 为空**（数组部形式）时其
    value 展开，否则截断——`{a=1, g()}` 展开、`{g(), a=1}` 截断。
  ReturnStep.values 末位同理展开；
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
class Paren(Node):
    """`(exp)`：单值调整（截断内层调用的多值展开）。"""
    expr: object  # expr


@node
class FuncLit(Node):
    params: list   # [str]
    body: object   # Block
    varargs: bool = False


@node
class BinOp(Node):
    op: str      # + - // % ^ .. == ~= < <= > >= and or & | ~ << >>（* / 同族）
    lhs: object  # expr
    rhs: object  # expr


@node
class UnOp(Node):
    op: str       # not - # ~（按位非）
    operand: object  # expr


@node
class Vararg(Node):
    pass  # 表达式位置的 ...


@node
class TableEntry(Node):
    """表构造器字段（源序保真）：key=None 是数组部 `exp`，否则 `[k]=exp` 或
    `name=exp`（name=v 的键为 Lit 字符串）。"""
    key: object = None   # expr | None
    value: object        # expr


@node
class TableLit(Node):
    entries: list  # [TableEntry] 按源码顺序（末位数组部 entry 决定多值展开）


EXPR_CLASSES = (Lit, ConstRef, Name, Field, DynIndex, Invoke, Call, Paren,
                FuncLit, BinOp, UnOp, Vararg, TableEntry, TableLit)
# TableEntry 是 TableLit 的部件，不是独立表达式——不进 EXPR 组
EXPR.extend(c.__name__ for c in EXPR_CLASSES if c is not TableEntry)

for _c in EXPR_CLASSES:
    _c.SCHEMA = {
        "value": "any", "name": "str", "id": "str",
        "obj": "expr", "key": "expr", "method": "str", "args": ["expr"],
        "callee": "expr", "expr": "expr",
        "params": ["str"], "varargs": "bool", "body": "node:Block",
        "op": "str", "lhs": "expr", "rhs": "expr", "operand": "expr",
        "entries": ["node:TableEntry"],
    }
TableEntry.SCHEMA = {"key": "expr", "value": "expr"}
