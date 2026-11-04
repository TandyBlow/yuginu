# -*- coding: utf-8 -*-
"""wire.export_params — v8 参数装配：闭判据调用、完整身份联表、尾部投影。

只调用已关闭的纯判据（actions.identity/dimension_states、reasons.record_facts），
不读取 v7、actions、reasons 旁路冻结产物、探测 JSON 或旧 run.json。全部行
（含无维族）先过同一身份闸；适配器产出带完整身份键的临时行，与本次原子
候选按 (path,site,atom_type) 核对集合全等及 function 后投影
actions={applicable,dimensions}、reasons={applicable,reason,syntax}，
就地尾追为原子行的 actions/reasons 两键（v7 行字节前缀契约见计划 §四.1）。
重复/缺失/额外键、function 不符、原子已有保留新键均报 ParamError(assembly)；
判据异常按首个失败阶段包成 ParamError(actions/reasons)，由驱动整卡丢弃并
分账。维/根节点类型回查本次 AST（missing/不适用无根类型），随行返回供
摘要 non_const_nodes/root_nodes 记账。
"""
from .actions import DIMENSIONS, dimension_states, identity
from .export_params_summary import fold
from .reasons import record_facts


class ParamError(Exception):
    """带失败阶段的参数装配错误；stage∈{actions,reasons,assembly}，
    消息由驱动清洗后追加进 card errors（finalize_card 前）。"""

    def __init__(self, stage, message):
        super().__init__(message)
        self.stage = stage


def _actions_row(script, record):
    """动作层临时行投影体：全部行先过身份闸，四族按维声明推导三态。"""
    site, atom = record["site"], record["atom_type"]
    identity(script, site, record.get("function"), atom)
    if atom not in DIMENSIONS:
        return {"applicable": False, "dimensions": {}}, {}
    states, kinds = dimension_states(script, site, atom)
    return {"applicable": True, "dimensions": states}, kinds


def _reasons_row(script, record):
    """REASON 层临时行投影体：record_facts 内部先过同一身份闸。"""
    row, kind = record_facts(script, record)
    return {k: row[k] for k in ("applicable", "reason", "syntax")}, kind


def attach(script, path, atoms):
    """整脚本参数装配：成功就地尾追 actions/reasons 两键，返回
    {(path,site,atom_type): {"dims": {维: 根类型}, "root": 根类型}}；
    任何失败 raise ParamError，调用方丢弃该卡全部成功贡献。候选完整
    身份（含行自身 path——源自脚本内 source.path）必须与驱动 SQL path
    一致，摘要折叠按行自身 path 查节点类型，错位即结构损坏。"""
    temp, kinds = {}, {}
    for record in atoms:
        if record.get("path") != path:
            raise ParamError("assembly", f"param_path_mismatch "
                             f"{record.get('path')!r} != {path!r}")
        key = (path, record["site"], record["atom_type"])
        if key in temp:
            raise ParamError("assembly", f"param_duplicate_key {key}")
        if "actions" in record or "reasons" in record:
            raise ParamError("assembly", f"reserved_key_present {key}")
        try:
            act, dim_kinds = _actions_row(script, record)
        except Exception as exc:
            raise ParamError("actions", f"{type(exc).__name__}: {exc}") \
                from None
        try:
            rea, root_kind = _reasons_row(script, record)
        except Exception as exc:
            raise ParamError("reasons", f"{type(exc).__name__}: {exc}") \
                from None
        temp[key] = (record, record.get("function"), act, rea)
        kinds[key] = {"dims": dim_kinds, "root": root_kind}
    atom_keys = {(path, r["site"], r["atom_type"]) for r in atoms}
    if len(temp) != len(atoms) or set(temp) != atom_keys:
        raise ParamError("assembly", f"param_join_mismatch {path} "
                         f"{len(temp)} vs {len(atom_keys)}")
    for key, (record, function, act, rea) in temp.items():
        if record.get("function") != function:
            raise ParamError("assembly", f"param_function_mismatch {key}")
        record["actions"], record["reasons"] = act, rea
    return kinds


def assemble(script, path, atoms):
    """attach+fold 合一入口：折叠期节点类型缺失等装配缺陷同样按
    ParamError(assembly) 抛出——驱动单点捕获，逐卡隔离边界完整。"""
    kinds = attach(script, path, atoms)
    try:
        return kinds, fold(atoms, kinds)
    except (KeyError, ValueError) as exc:
        raise ParamError("assembly", f"{type(exc).__name__}: {exc}") \
            from None
