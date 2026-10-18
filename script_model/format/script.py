# -*- coding: utf-8 -*-
"""script — V2 顶层结构 CardScript（一张卡/一件公共库的完整含义层记录）。

- functions：脚本全部命名函数（含 initial_effect 与各处理函数），处理函数
  优先模型的唯一函数体存储；效果内匿名函数字面量不入此表（留在表达式树）；
- effects：全部实际注册的效果（origin 与①lifecycle 同口径）；
- shared_slots：跨函数/跨脚本共享变量台账（含 aux 槽与未解析写者降级）；
- status=partial 当且仅当存在 UNEXPLAINED 节点（逐节点标记在此汇总）；
- engine_env：引擎环境假设（命名空间/注入全局/常量口径/公共库哈希），
  对应缺口表「引擎注入全局」与「依赖未解析降级」两项裁决（spec §8）。
"""
from .base import Node, node


@node
class FunctionDef(Node):
    params: list   # [str]
    body: object   # Block
    varargs: bool = False
    role: str = ""        # 自由描述：handler/initial/helper（评审可读性）


@node
class SourceRef(Node):
    path: str      # zip 内路径，如 script/c2139640.lua
    sha256: str
    zip_sha256: str


@node
class LibRef(Node):
    name: str      # utility / procedure
    sha256: str


@node
class EngineEnv(Node):
    namespaces: list = None        # [str] 引擎提供命名空间：Duel/Effect/Group/Card
    injected_globals: list = None  # [str] 每脚本注入：self_code/self_table
    constants_policy: str = ""     # 常量口径说明（符号名保留，取值待依赖确认）
    libs: list = None              # [LibRef]


@node
class CardScript(Node):
    format_version: str    # 恒显式，const "2.0"（格式头）
    card_id: int = None    # kind=card 时必填（schema allOf 条件必填）；lib 省略
    kind: object = None            # ("enum", card/lib)
    source: object = None          # SourceRef
    engine_env: object = None      # EngineEnv
    top_body: object = None        # Block 脚本顶层语句（如 local s,id=GetID() 绑定）
    functions: object = None       # {dotted_name: FunctionDef}
    effects: list = None           # [EffectRecord]
    shared_slots: list = None      # [SharedSlot]
    status: object                 # ("enum", complete/partial)（必填）
    unexplained_ids: list          # [str] 引用键汇总（必填；逐节点标记不挪动）


_CARD_ENUMS = {
    CardScript: {"kind": ("card", "lib"),
                 "status": ("complete", "partial")},
}
_CARD_ENUMS[FunctionDef] = {}
_CARD_ENUMS[SourceRef] = {}
_CARD_ENUMS[LibRef] = {}
_CARD_ENUMS[EngineEnv] = {}
for _c, _e in _CARD_ENUMS.items():
    _c.ENUMS = _e
    _c.SCHEMA = {
        "params": ["str"], "varargs": "bool", "body": "node:Block",
        "role": "str",
        "path": "str", "sha256": "str", "zip_sha256": "str",
        "name": "str",
        "namespaces": ["str"], "injected_globals": ["str"],
        "constants_policy": "str", "libs": ["node:LibRef"],
        "format_version": "str", "card_id": "int",
        "kind": ("enum", _e.get("kind", ())),
        "format_version": ("const", "2.0"),
        "top_body": "node:Block",
        "source": "node:SourceRef", "engine_env": "node:EngineEnv",
        "functions": "func_map", "effects": ["node:EffectRecord"],
        "shared_slots": ["node:SharedSlot"],
        "status": ("enum", _e.get("status", ())),
        "unexplained_ids": ["str"],
    }
