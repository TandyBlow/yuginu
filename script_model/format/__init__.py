# -*- coding: utf-8 -*-
"""format — AtomEffect V2 含义层格式（②交付：dataclass+JSON Schema+固定样例）。

分层：本包只定义格式与校验，不做 Lua→V2 转换（③ convert 的职责）。
"""
from .base import Node, Unexplained, check_types, from_dict, to_dict, NODES
from . import expr, steps, refs, effect, script  # noqa: F401 注册全部节点类
from .expr import (BinOp, Call, ConstRef, DynIndex, Field, FuncLit, Invoke, Lit,
                   Name, Paren, TableEntry, TableLit, UnOp, Vararg)
from .steps import (Assign, Block, Branch, BreakStep, CallStep, DoStep,
                    ForInStep, ForNumStep, GotoStep, IfStep, LabelStep,
                    LocalAssign, LocalFuncDef, RepeatStep, ReturnStep,
                    WhileStep)
from .refs import AssocCheck, ChainParam, LabelAction, OpInfo, RefNode, SharedSlot
from .effect import AttrAction, EffectRecord, PhasesView, RegEntry
from .script import CardScript, EngineEnv, FunctionDef, LibRef, SourceRef

__all__ = ["NODES", "Node", "Unexplained", "check_types", "from_dict", "to_dict",
           "Lit", "ConstRef", "Name", "Field", "DynIndex", "Invoke", "Call",
           "FuncLit", "BinOp", "UnOp", "Vararg", "Paren", "TableLit", "TableEntry",
           "Block", "Branch", "CallStep",
           "LocalAssign", "Assign", "IfStep", "WhileStep", "RepeatStep",
           "ForNumStep", "ForInStep", "DoStep", "BreakStep", "ReturnStep",
           "GotoStep", "LabelStep", "LocalFuncDef", "AssocCheck", "RefNode",
           "LabelAction", "OpInfo", "ChainParam", "SharedSlot", "AttrAction",
           "PhasesView", "RegEntry", "EffectRecord", "CardScript", "FunctionDef",
           "SourceRef", "LibRef", "EngineEnv"]
