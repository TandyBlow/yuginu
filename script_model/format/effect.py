# -*- coding: utf-8 -*-
"""effect — V2 效果记录（处理函数优先；属性动作有序不合并；不含评分参数）。

- 处理函数优先：handlers 只存引用（node_id），函数体在 CardScript.functions
  或效果内函数字面量节点；四阶段视图 PhasesView 只是发动型效果的视图，
  不是第二份存储（spec §5）；
- attrs：全部 Set* 调用按源码顺序入 AttrAction（字段级不合并，后写覆盖
  是引擎行为而动作史保留）；labels/label_object 是从 attrs 提升的便捷视图；
- op_info：SetOperationInfo 逐调用保真（脚本原生语义保留——灰流丽经
  IsHasCategory 响应的依据）；
- origin=create/global_effect/clone 与①lifecycle 同口径（调用位置单口径）。
"""
from .base import Node, node


@node
class AttrAction(Node):
    set: str          # Set* 方法名（SetType/SetCode/SetCategory/…）
    args: list        # [expr] 实参保真


@node
class PhasesView(Node):
    """发动型效果四阶段视图（槽位→处理函数 node_id；召唤手续/持续型不填）。"""
    activation_check: str = None  # 发动检查（condition）
    cost: str = None              # 代价（cost，含 chk 两分支）
    targets: str = None           # 对象（target，含 chk 两分支与 chkc 复核）
    resolution: str = None        # 结算（operation）


@node
class RegEntry(Node):
    via: str             # ("enum", c:RegisterEffect/Duel.RegisterEffect/
                         #        tc:RegisterEffect/other)；恒显式（评审关键）
    target: object = None  # expr 注册目标（卡/玩家）


@node
class EffectRecord(Node):
    node_id: str                 # 稳定引用键（spec §2）
    origin: object = None        # ("enum", create/global_effect/clone)
    clone_of: object = None      # expr（:Clone 源效果表达式）
    creation: object = None      # expr（CreateEffect 调用，含宿主卡）
    register: list = None        # [RegEntry]
    attrs: list = None           # [AttrAction] 有序不合并
    handlers: dict = None        # {role: node_id}（condition/cost/target/operation/
                                 #  value/procedure/...）
    view: object = None          # PhasesView（仅发动型）
    op_info: list = None         # [OpInfo]
    labels: list = None          # [LabelAction] 提升视图
    label_object: object = None  # RefNode（SetLabelObject 提升视图，最新指向）


EffectRecord.ENUMS = {"origin": ("create", "global_effect", "clone")}
EffectRecord.SCHEMA = {
    "node_id": "str",
    "origin": ("enum", EffectRecord.ENUMS["origin"]),
    "clone_of": "expr", "creation": "expr", "register": ["node:RegEntry"],
    "attrs": ["node:AttrAction"],
    "handlers": "role_map",  # {角色: node_id 字符串}；指向校验在 check.py
    "view": "node:PhasesView", "op_info": ["node:OpInfo"],
    "labels": ["node:LabelAction"], "label_object": "node:RefNode",
}
RegEntry.ENUMS = {"via": ("c:RegisterEffect", "Duel.RegisterEffect",
                          "tc:RegisterEffect", "other")}
RegEntry.SCHEMA = {
    "via": ("enum", RegEntry.ENUMS["via"]), "target": "expr",
}
AttrAction.SCHEMA = {"set": "str", "args": ["expr"]}
PhasesView.SCHEMA = {"activation_check": "str", "cost": "str",
                     "targets": "str", "resolution": "str"}
