# -*- coding: utf-8 -*-
"""runtime — rt_det 生成（裁决二口径 A）：调用按方法类别语义完整分类——
runtime=读取/玩家输入（Get*/Is*/Check*/Select*/Announce*/Toss*/Filter 等，
结果由引擎状态或玩家决定，恒标）；action=写操作（Destroy/Draw 等，仅结果
被消费时标）；pure=工具与其他（不标）。手写 22 点仅为初始正例，不按位置
特判；新增候选经 regold（rt_det=手写∨自动，布尔标注唯一）入样例，逐条
清单供人工确认，误标修正走本表而非样例。静态性判定与
format.rules._static_path 同口径（Name/Field 递归/Paren 透传）。

_READ_PREFIX 覆盖 Duel/Card/Group/Effect 各类读取与方法名段（GetID 注入
值同属读取类）；_ACTION_EXACT 只列"结果可能被消费"的写操作，丢弃结果的
写操作不标（spec：仅在 CallStep 丢弃结果的写操作不需要）。
"""
_READ_PREFIX = ("Select", "Announce", "Toss", "Get", "Is", "Check", "Filter")
_READ_EXACT = {"Merge"}
_ACTION_EXACT = {"Destroy", "Release", "Remove", "SpecialSummon",
                 "SpecialSummonStep", "Draw", "DiscardDeck", "SendtoGrave",
                 "SendtoHand", "SendtoDeck", "ShuffleDeck", "ShuffleHand",
                 "ShuffleExtra"}


def classify_method(m):
    """'runtime'（读取/玩家输入）/ 'action'（写操作）/ 'pure'（工具等）。"""
    if m.startswith(_READ_PREFIX) or m in _READ_EXACT:
        return "runtime"
    return "action" if m in _ACTION_EXACT else "pure"


def is_static(e):
    """V2 callee/obj 静态名：Name、Field(obj 递归)、Paren 透传。"""
    k = type(e).__name__
    if k == "Name":
        return True
    if k == "Field":
        return is_static(e.obj)
    return k == "Paren" and is_static(e.expr)


def mark(e, consumed=True):
    """就地置 rt_det：间接 callee/obj 恒标；读取类恒标；写操作类仅消费位
    标；pure 不标。非调用表达式原样返回。"""
    k = type(e).__name__
    if k == "Paren":
        return mark(e.expr, consumed)
    if k == "Invoke":
        indirect, m = not is_static(e.obj), e.method
    elif k == "Call":
        indirect, m = not is_static(e.callee), _method(e.callee)
    else:
        return
    kind = classify_method(m)
    e.rt_det = indirect or kind == "runtime" or (kind == "action" and consumed)


def _method(callee):
    """V2 Call 的被调方法末段名；动态 callee 返回 ''。"""
    while type(callee).__name__ == "Paren":
        callee = callee.expr
    k = type(callee).__name__
    return callee.name if k == "Field" else (
        callee.id if k == "Name" else "")
