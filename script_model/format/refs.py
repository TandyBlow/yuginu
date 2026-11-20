# -*- coding: utf-8 -*-
"""refs — V2 引用与状态模型（指向什么/关联是否有效/何事件清除，三分开记录）。

- RefNode：引用槽。不预设有效期——cleared_by 空列表=未记录，非"永不失效"；
  具体失效事件依同版引擎确认（spec §6）；
- LabelAction：效果标签动作（SetLabel 数值 / SetLabelObject 对象），有序不合并
  （后写覆盖是引擎行为，动作史保留——评审"不合并同字段动作"）；
- OpInfo：SetOperationInfo 逐调用保真（脚本原生语义，含义层保留）；
- ChainParam：链上参数槽（SetTargetPlayer/Param 写、GetChainInfo 读）；
- SharedSlot：跨函数/跨脚本共享变量（含 aux 命名空间槽位与未解析写者的降级）。
"""
from .base import Node, node


@node
class AssocCheck(Node):
    op: str                 # 如 IsRelateToEffect / IsRelateToChain / IsHasCategory
    against: str = ""       # 对照节点 node_id（效果/卡引用），空=引擎内部对照


@node
class RefNode(Node):
    ref_kind: object  # ("enum", player/card/group/effect/function/chain_param/unknown)
    points_to: object = None   # expr（指向什么）
    assoc_checks: list = None  # [AssocCheck]（关联有效性检查记录）
    cleared_by: list = None    # [str]（改变/清除该状态的事件，依引擎核对逐条补）


@node
class LabelAction(Node):
    target: object         # ("enum", self/label_object)（SetLabel / SetLabelObject）
    value: object = None   # expr（数值标签）
    obj_ref: object = None # RefNode（对象标签指向什么）


@node
class OpInfo(Node):
    args: list            # [expr] 调用实参保真（首参=连锁 0 号效果）
    categories: list = None  # [str] CATEGORY_* 符号名（可多个）
    count: object = None  # expr 数量（未知不默认 1——缺席即未静态可知）
    target: object = None  # expr 目标玩家/对象
    locations: list = None  # [str] LOCATION_* 符号名


@node
class ChainParam(Node):
    slot: object           # ("enum", target_player/target_param/ev/ep/custom)
    written_by: list = None  # [str] node_id（SetTargetPlayer/Param 等写入点）
    read_by: list = None     # [str] node_id（GetChainInfo 等读取点）


@node
class SharedSlot(Node):
    name: str              # 全名，如 aux.GCheckAdditional
    scope: object = None   # ("enum", aux/script/global)
    declared: str = ""     # 声明方式（lib 协议置 nil / local 首写 / 字段首写）
    writers: list = None   # [str] node_id
    readers: list = None   # [str] node_id
    unresolved_writer: object = None  # Unexplained（静态不可知写者的降级记录）


ENUMS = {
    RefNode: {"ref_kind": ("player", "card", "group", "effect", "function",
                           "chain_param", "unknown")},
    LabelAction: {"target": ("self", "label_object")},
    ChainParam: {"slot": ("target_player", "target_param", "ev", "ep", "custom")},
    SharedSlot: {"scope": ("aux", "script", "global")},
}
RefNode.ENUMS = ENUMS[RefNode]
RefNode.SCHEMA = {
    "ref_kind": ("enum", ENUMS[RefNode]["ref_kind"]),
    "points_to": "expr", "assoc_checks": ["node:AssocCheck"],
    "cleared_by": ["str"],
}
AssocCheck.SCHEMA = {"op": "str", "against": "str"}
LabelAction.ENUMS = ENUMS[LabelAction]
LabelAction.SCHEMA = {
    "target": ("enum", ENUMS[LabelAction]["target"]),
    "value": "expr", "obj_ref": "node:RefNode",
}
OpInfo.SCHEMA = {
    "args": ["expr"], "categories": ["str"], "count": "expr",
    "target": "expr", "locations": ["str"],
}
ChainParam.ENUMS = ENUMS[ChainParam]
ChainParam.SCHEMA = {
    "slot": ("enum", ENUMS[ChainParam]["slot"]),
    "written_by": ["str"], "read_by": ["str"],
}
SharedSlot.ENUMS = ENUMS[SharedSlot]
SharedSlot.SCHEMA = {
    "name": "str", "scope": ("enum", ENUMS[SharedSlot]["scope"]),
    "declared": "str", "writers": ["str"], "readers": ["str"],
    "unresolved_writer": "node:Unexplained",
}
