# -*- coding: utf-8 -*-
"""base — V2 节点基类与标签式序列化。

约定（详见 docs/format/spec.md）：
- 每个节点对象带 `"node"` 标签=类名，JSON 与 dataclass 一一对应；
- 所有节点 dataclass 为 kw_only 且继承 Node：公共字段 span（源码起始行，1 基，
  与①明细同源）与 unexplained（UNEXPLAINED 标记；缺席即该节点完整）；
- 类属性 SCHEMA 声明各字段的 schema 类型记号，供 gen_schema 与 check 共用
  （单一事实源）。
- 记号："str"/"int"/"num"/"bool"/"any" 标量；"expr"/"step" 任意表达式/步骤节点；
  "node:类名" 具名节点；[记号] 列表；("enum",(值,...)) 受限字符串；
  ("const",v) 字面常量；"role_map" dict[str,str]；"lvalue" Name/Field/DynIndex；
  "func_map" dict[str,FunctionDef]。
  必填字段（无默认值）取 None（nil 字面量等）也照常序列化。
"""
import dataclasses
from dataclasses import dataclass, fields
from typing import List, Optional

NODES = {}


def node(cls):
    cls.KIND = cls.__name__
    NODES[cls.__name__] = cls
    return dataclass(kw_only=True)(cls)


@node
class Node:
    span: Optional[int] = None
    unexplained: Optional["Unexplained"] = None
    rt_det: bool = False  # 运行时求值（玩家选择/随机/引擎状态），计算已完整保存


@node
class Unexplained(Node):
    """UNEXPLAINED：附失败原因，计入未完成（区别于运行时求值 rt_det）。"""
    code: str
    detail: str = ""


Unexplained.SCHEMA = {"code": "str", "detail": "str"}


def _required(f):
    return (f.default is dataclasses.MISSING
            and f.default_factory is dataclasses.MISSING)


def _convert(v):
    if (isinstance(v, dict) and isinstance(v.get("node"), str)
            and v["node"] in NODES):
        return from_dict(v)
    if isinstance(v, list):
        return [_convert(x) for x in v]
    if isinstance(v, dict):
        return {k: _convert(x) for k, x in v.items()}
    return v


def from_dict(d):
    """带 node 标签的 dict → 节点实例（缺省字段用默认值）。"""
    cls = NODES[d["node"]]
    kw = {k: _convert(v) for k, v in d.items() if k != "node"}
    return cls(**kw)


def to_dict(n):
    """节点 → dict：node 标签 + 非 None 可选字段，按声明序（键序稳定）。"""
    d = {"node": n.KIND}
    for f in fields(n):
        v = getattr(n, f.name)
        if not _required(f) and v == f.default:
            continue  # 可选字段等于默认值（含 None/False/""）一律省略
        if isinstance(v, Node):
            d[f.name] = to_dict(v)
        elif isinstance(v, list):
            d[f.name] = [to_dict(x) if isinstance(x, Node) else x for x in v]
        elif isinstance(v, dict):
            d[f.name] = {k: to_dict(x) if isinstance(x, Node) else x
                         for k, x in v.items()}
        else:
            d[f.name] = v
    return d


def check_key_order(d, errs, path):
    """键序须符合声明序、默认值可选键省略；递归覆盖所有容器（含 functions
    这类普通映射，否则 FunctionDef 键序逆转静默）。"""
    if isinstance(d, list):
        for i, x in enumerate(d):
            check_key_order(x, errs, f"{path}[{i}]")
        return
    if not isinstance(d, dict):
        return
    tag = d.get("node")
    cls = NODES.get(tag) if isinstance(tag, str) else None
    if cls is not None:
        expected = ["node"]
        for f in fields(cls):
            if f.name in d:
                if not _required(f) and d[f.name] == f.default:
                    errs.append(f"{path}: {f.name} 等于默认值应省略")
                expected.append(f.name)
        if list(d.keys()) != expected:
            errs.append(f"{path}: 键序 {list(d.keys())} != 声明序 {expected}")
    for v in d.values():
        check_key_order(v, errs, path)


EXPR: List[str] = []   # expr.py 填充
STEP: List[str] = []   # steps.py 填充


def _is_kind(v, group):
    return isinstance(v, Node) and type(v).__name__ in group


def _check_val(mark, v, path):
    """标量记号校验单个值 → 错误列表。"""
    if isinstance(mark, tuple) and mark[0] == "enum":
        return [] if v in mark[1] else [f"{path}: {v!r} 不在枚举 {mark[1]}"]
    if isinstance(mark, tuple) and mark[0] == "const":
        return [] if v == mark[1] else [f"{path}: {v!r} != 常量 {mark[1]!r}"]
    if mark == "lvalue":
        return [] if _is_kind(v, {"Name", "Field", "DynIndex"}) else             [f"{path}: 赋值目标须为 Name/Field/DynIndex，得 {type(v).__name__}"]
    if mark == "role_map":
        if not isinstance(v, dict):
            return [f"{path}: 应为对象"]
        return [f"{path}: handlers 值须为字符串（node_id）"
                for k, x in v.items() if not isinstance(x, str)]
    if mark == "func_map":
        errs = []
        for k, x in (v or {}).items():
            errs += _check_val("node:FunctionDef", x, f"{path}.{k}")
            errs += check_types(x, f"{path}.{k}")
        return errs
    if mark.startswith("node:"):
        want = mark[5:]
        if not _is_kind(v, {want}):
            return [f"{path}: 应为 {want}，得 {type(v).__name__}"]
        return check_types(v, path)
    if mark == "expr":
        return [] if _is_kind(v, EXPR) else \
            [f"{path}: 应为表达式节点，得 {type(v).__name__}"]
    if mark == "step":
        return [] if _is_kind(v, STEP) else \
            [f"{path}: 应为步骤节点，得 {type(v).__name__}"]
    if mark == "str":
        return [] if isinstance(v, str) else [f"{path}: 应为字符串"]
    if mark == "int":
        return [] if isinstance(v, int) and not isinstance(v, bool) \
            else [f"{path}: 应为整数"]
    if mark == "num":
        return [] if isinstance(v, (int, float)) and not isinstance(v, bool) \
            else [f"{path}: 应为数值"]
    if mark == "bool":
        return [] if isinstance(v, bool) else [f"{path}: 应为布尔"]
    return []  # any


def check_types(obj, path="root"):
    """按各类 SCHEMA 声明递归校验节点树 → 错误列表（check.py 汇总）。"""
    errs = []
    if isinstance(obj, list):
        for x in obj:
            errs += check_types(x, path)
        return errs
    if not isinstance(obj, Node):
        return [f"{path}: 非节点 {type(obj).__name__}"]
    marks = getattr(type(obj), "SCHEMA", {})
    for f in fields(type(obj)):
        v = getattr(obj, f.name)
        if f.name == "unexplained":
            if v is not None:
                errs += check_types(v, f"{path}.unexplained")
            continue
        if f.name == "rt_det" and v is False:
            continue
        if v is None:
            continue
        mark = marks.get(f.name, "any")
        if isinstance(mark, list):
            if not isinstance(v, list):
                errs.append(f"{path}.{f.name}: 应为列表")
                continue
            for i, x in enumerate(v):
                sub = f"{path}.{f.name}[{i}]"
                if isinstance(x, Node):
                    errs += check_types(x, sub)
                errs += _check_val(mark[0], x, sub)
        elif isinstance(v, list):
            errs.append(f"{path}.{f.name}: 应为 {mark}，得列表")
        else:
            if isinstance(v, Node):
                errs += check_types(v, f"{path}.{f.name}")
            errs += _check_val(mark, v, f"{path}.{f.name}")
    return errs
