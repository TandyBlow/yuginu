# -*- coding: utf-8 -*-
"""gen_schema — 由 dataclass 模型生成 JSON Schema（draft 2020-12）。

单一事实源=节点类的 SCHEMA/ENUMS 声明；落盘文件由本模块生成后提交，
check.py 比对落盘文件与重新生成结果防漂移。用法：
  python -m script_model.format.gen_schema > schema.json
"""
import dataclasses
import json
import sys

from . import script as _script  # noqa: F401 确保全部模块注册
from . import effect, expr, refs, steps
from .base import NODES

_DEFS = {}


def _mark_to_schema(mark):
    if isinstance(mark, tuple) and mark[0] == "enum":
        return {"type": "string", "enum": list(mark[1])}
    if isinstance(mark, tuple) and mark[0] == "const":
        return {"const": mark[1]}
    if isinstance(mark, list):
        return {"type": "array", "items": _mark_to_schema(mark[0])}
    if mark == "str":
        return {"type": "string"}
    if mark == "int":
        return {"type": "integer"}
    if mark == "num":
        return {"type": "number"}
    if mark == "bool":
        return {"type": "boolean"}
    if mark == "any":
        return {}
    if mark == "func_map":
        return {"type": "object", "additionalProperties": {"$ref": "#/$defs/FunctionDef"}}
    if mark == "role_map":
        return {"type": "object", "additionalProperties": {"type": "string"}}
    if mark == "lvalue":
        return {"anyOf": [{"$ref": f"#/$defs/{n}"}
                          for n in ("Name", "Field", "DynIndex")]}
    if mark.startswith("node:"):
        return {"$ref": f"#/$defs/{mark[5:]}"}
    if mark == "expr":
        return {"anyOf": [{"$ref": f"#/$defs/{n}"} for n in expr.EXPR]}
    if mark == "step":
        return {"anyOf": [{"$ref": f"#/$defs/{n}"} for n in steps.STEP]}
    raise ValueError(f"未知 schema 记号: {mark!r}")


def build():
    for name, cls in sorted(NODES.items()):
        req, props = [], {}
        marks = getattr(cls, "SCHEMA", {})
        for f in dataclasses.fields(cls):
            if f.name in ("span", "unexplained", "rt_det"):
                continue
            if f.name not in marks:
                raise ValueError(f"{name}.{f.name} 缺显式 SCHEMA 记号"
                                 "（漏写会静默变 any——禁止）")
        for f in dataclasses.fields(cls):
            if f.default is dataclasses.MISSING:
                req.append(f.name)
            if f.name == "span":
                props[f.name] = {"type": "integer", "minimum": 1}
            elif f.name == "rt_det":
                props[f.name] = {"type": "boolean"}
            elif f.name == "unexplained":
                props[f.name] = {"$ref": "#/$defs/Unexplained"}
            else:
                props[f.name] = _mark_to_schema(marks.get(f.name, "any"))
        _DEFS[name] = {
            "type": "object", "additionalProperties": False,
            "properties": {"node": {"const": name}, **props},
            "required": ["node"] + req,
        }
    _DEFS["CardScript"]["allOf"] = [{
        "if": {"properties": {"kind": {"const": "card"}}, "required": ["kind"]},
        "then": {"required": ["card_id", "source"]},
    }]  # kind=card 条件必填；kind=lib（utility/procedure）省略 card_id
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://yuginu.local/script_model/format/atom_effect_v2.schema.json",
        "title": "AtomEffect V2 CardScript",
        "$ref": "#/$defs/CardScript",
        "$defs": _DEFS,
    }


def main():
    json.dump(build(), sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
