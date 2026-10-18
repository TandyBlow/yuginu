# -*- coding: utf-8 -*-
"""check — ②固定样例与格式一致性验证（schema-first，十道检查）。

① 样例清单与文件完整性（samples.py）：glob 与 EXPECTED_CARDS 一一对应（删样例
   即 FAIL），.lua 存在且 SHA-256 == source.sha256（.lua 经 .gitattributes
   按字节保留），zip 可达时复核 zip_sha256、不可达跳过；
② JSON Schema：schema-first，样例先过落盘 schema 再做对象级检查；
③ 防漂移：落盘 schema 与模型重新生成一致（含「字段缺显式 SCHEMA 记号即生成
   报错」的完整性约束）；
④ round-trip：JSON → dataclass → JSON **结构等价**（canonical 逐键一致）且
   **键序稳定**（按 dataclass 声明序、默认值键省略；键序检查对普通映射容器
   同样下钻）；
⑤ 类型树：按各类 SCHEMA 记号递归校验；
⑥⑦⑧⑨⑩ 引用与一致性检查的实现见 rules.py（遍历纪律/步骤引用 #n/view 适用
   范围/UNEXPLAINED 集合/状态一致）。

任何一步异常都汇总为 FAIL，不抛 traceback（二轮评审：转换崩溃与结构错误
必须进错误清单，不允许中断其余样例的检查）。

用法：python -m script_model.format.check
"""
import json
import sys
from pathlib import Path

import jsonschema

from .base import check_key_order, check_types, from_dict, to_dict
from .gen_schema import build
from .rules import _check_refs, _resolve
from .samples import check_files
from .script import CardScript

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "format" / "samples"
SCHEMA = Path(__file__).resolve().parent / "schema" / "atom_effect_v2.schema.json"


def _canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def check_sample(path, schema, errs):
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # 非法 JSON 也进清单（三审：文件级异常不许 traceback）
        errs.append(f"{path.name}: JSON 解析失败 {type(e).__name__}: {e}")
        return (path, {})
    for e in jsonschema.Draft202012Validator(schema).iter_errors(raw):
        errs.append(f"{path.name}: schema: {e.message[:160]}")
    if not isinstance(raw, dict):
        errs.append(f"{path.name}: 顶层不是对象（详见 schema 错误），跳过对象级检查")
        return (path, {})
    try:
        check_key_order(raw, errs, path.name)
        cs = from_dict(raw)
        rt = to_dict(cs)
        if not isinstance(cs, CardScript):
            errs.append(f"{path.name}: 顶层不是 CardScript")
        if _canon(rt) != _canon(raw):
            errs.append(f"{path.name}: round-trip 结构不一致")
        errs.extend(f"{path.name}: {e}" for e in check_types(cs))
        chk: dict = {}
        _check_refs(raw, chk)
        _resolve(chk, raw, errs, path.name)
    except Exception as e:  # 结构性意外一律进清单，不中断
        errs.append(f"{path.name}: 对象级检查异常 {type(e).__name__}: {e}")
    return (path, raw if isinstance(raw, dict) else {})


def main():
    errs = []
    try:
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        if _canon(schema) != _canon(build()):
            errs.append("schema 落盘文件与模型重新生成不一致（防漂移）")
    except Exception as e:
        print("FAIL", f"schema 生成失败（缺显式记号等）: {e}")
        return 1
    raw_by_card = {}
    for p in sorted(SAMPLES.glob("*.json")):
        cid = int(p.stem[1:]) if p.stem[1:].isdigit() else -1
        raw_by_card[cid] = check_sample(p, schema, errs)
    try:
        check_files(SAMPLES, raw_by_card, errs)
    except Exception as e:
        errs.append(f"文件完整性检查异常 {type(e).__name__}: {e}")
    for e in errs:
        print("FAIL", e)
    print(f"check: {len(errs)} 处不一致" if errs else "check: 全部通过")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
