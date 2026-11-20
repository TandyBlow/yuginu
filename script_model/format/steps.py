# -*- coding: utf-8 -*-
"""steps — V2 步骤与控制流节点（有序步骤块；分支显式）。

- Block 是唯一容器：body 有序步骤列表，顺序即执行序；
- IfStep.branches 是 if/elseif/else 的分支链（与①作用域机口径一致：
  elseif 是链上后续分支，非嵌套 If）；orelse=None 表示无 else；
- Goto/Label（缺口表 MISS 两项的表达裁决，证据与语义见 spec §8.1）：
  label 记源码标签名，goto 跳转目标=同函数体内同名 LabelStep；
- RepeatStep 语义为 body 先行、cond 后测（repeat…until）；
- LocalFuncDef 是 `local function f() end` 的糖（=LocalAssign+FuncLit）。
"""
from .base import STEP, Node, node


@node
class Block(Node):
    body: list  # [step]


@node
class Branch(Node):
    cond: object  # expr
    body: object  # Block


@node
class CallStep(Node):
    expr: object  # expr（Call/Invoke，求值结果丢弃）


@node
class LocalAssign(Node):
    targets: list  # [Name]（局部声明，作用域=所在块）
    values: list   # [expr]（可短于 targets，缺位=nil）


@node
class Assign(Node):
    targets: list  # [Name|Field|DynIndex]
    values: list   # [expr]


@node
class IfStep(Node):
    branches: list           # [Branch]（if + elseif*）
    orelse: object = None    # Block | None


@node
class WhileStep(Node):
    cond: object  # expr
    body: object  # Block


@node
class RepeatStep(Node):
    body: object  # Block（先行）
    cond: object  # expr（until 条件，后测）


@node
class ForNumStep(Node):
    var: str       # 循环变量名（块内遮蔽外层，同①作用域机）
    start: object  # expr
    stop: object   # expr
    body: object   # Block（无体的循环不合法）
    step: object = None  # expr | None（步长，缺省 1）


@node
class ForInStep(Node):
    targets: list  # [str]（循环变量，可多个）
    iter_exprs: list  # [expr]（迭代器表达式）
    body: object  # Block


@node
class DoStep(Node):
    body: object  # Block（纯作用域块）


@node
class BreakStep(Node):
    pass


@node
class ReturnStep(Node):
    values: list = None  # [expr]（多返回值保序；None=无值 return）


@node
class GotoStep(Node):
    label: str  # 目标标签名（同函数体内解析）


@node
class LabelStep(Node):
    label: str  # ::name:: 定义


@node
class LocalFuncDef(Node):
    name: str      # 函数名
    func: object   # FuncLit


STEP_CLASSES = (Block, Branch, CallStep, LocalAssign, Assign, IfStep, WhileStep,
                RepeatStep, ForNumStep, ForInStep, DoStep, BreakStep, ReturnStep,
                GotoStep, LabelStep, LocalFuncDef)
# Branch 是 IfStep 的部件，不是独立步骤——不进 STEP 组
STEP.extend(c.__name__ for c in STEP_CLASSES if c is not Branch)

for _c in STEP_CLASSES:
    _c.SCHEMA = {
        "body": ["step"], "cond": "expr",
        "expr": "expr", "targets": ["str"], "values": ["expr"],
        "branches": ["node:Branch"], "orelse": "node:Block",
        "var": "str", "start": "expr", "stop": "expr", "step": "expr",
        "iter_exprs": ["expr"], "label": "str", "name": "str",
        "func": "node:FuncLit",
    }
Branch.SCHEMA = {"cond": "expr", "body": "node:Block"}
LocalAssign.SCHEMA["targets"] = ["node:Name"]  # 局部声明目标恒为名字
Assign.SCHEMA["targets"] = ["lvalue"]          # 赋值目标限名字/字段/动态索引
for _c in (WhileStep, RepeatStep, ForNumStep, ForInStep, DoStep):
    _c.SCHEMA["body"] = "node:Block"  # 循环/纯块的体是块，不是语句列表
