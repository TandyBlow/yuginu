# -*- coding: utf-8 -*-
"""effect — 效果装配：`local eN=<创建调用>`（识别见 creator.py）建
EffectRecord（库 helper 附 lib_created_effect UNEXPLAINED）；块结构按源序
递归，作用域栈隔离同名效果变量（创建点重名消歧 #2/#3…），其后调用按接收者
归属：RegisterEffect 读效果实参、Set* 按接收者、未知接收者顺延 cur。
SetX 进 attrs/五类角色进 handlers 派生 PhasesView；SetLabel(SetObject) 提升
labels/label_object；SetOperationInfo 提升 OpInfo；RegisterEffect → register。
效果建模含非 initial 顶层函数（script 层加 @函数末段名 后缀）。
"""
from script_model.format.base import Unexplained, to_dict
from script_model.format.effect import (AttrAction, EffectRecord, PhasesView,
                                        RegEntry)
from script_model.format.refs import LabelAction, RefNode

from .creator import _callee_name, _kind, is_creator
from .expr import _blocks, _call_parts, _cls, cv_expr
from .opinfo import lift, opinfo

_ROLE = {"SetCondition": ("condition", "activation_check"),
         "SetCost": ("cost", "cost"), "SetTarget": ("target", "targets"),
         "SetOperation": ("operation", "resolution"),
         "SetValue": ("value", None)}
_VIEW_ORDER = (("activation_check", "condition"), ("cost", "cost"),
               ("targets", "target"), ("resolution", "operation"))


def assemble(fn_body, unexplained_ids, fn_bodies=None):
    """函数体 → [EffectRecord]；块作用域与归属见 _block/_route；处理函数
    体内 SetOperationInfo 同提升。"""
    st = {"unexp": unexplained_ids, "fns": fn_bodies or {}, "effects": [],
          "scopes": [{}], "used": set(), "cur": None}
    _block(st, fn_body)
    for rec in st["effects"]:
        lift(rec, st["fns"])
        _derive_view(rec)
        rec.labels = rec.labels or None
        rec.op_info = rec.op_info or None
        rec.register = rec.register or None
    return st["effects"]


def _block(st, body):
    """块遍历：进块压作用域、出块弹出；If/循环子块按源序递归（expr._blocks）。"""
    st["scopes"].append({})
    for s in body.body:
        vid = is_creator(s)
        if vid is not None:
            _create(st, vid, s)
            continue
        recv, method = _call_parts(s)
        rec, name = _route(st, s, recv, method)
        if rec is not None:
            _absorb(rec, s, name)
        for b in _blocks(s):
            _block(st, b)
    st["scopes"].pop()


def _lookup(st, name):
    """效果变量按作用域栈由内向外解析。"""
    for sc in reversed(st["scopes"]):
        if name in sc:
            return sc[name]
    return None


def _create(st, vid, s):
    """创建入当前作用域；node_id 全函数唯一，重名追加 #2/#3…（对齐步骤 #n）。"""
    name, k = vid, 1
    while name in st["used"]:
        k += 1
        name = f"{vid}#{k}"
    st["used"].add(name)
    rec = _new_effect(name, s, st["unexp"])
    st["scopes"][-1][vid] = rec
    st["effects"].append(rec)
    st["cur"] = rec


def _route(st, s, recv, method):
    """归属 → (记录, 作用域变量名或None)。RegisterEffect 读效果实参（动态
    形态顺延 cur）；Set* 按接收者；其余未知接收者顺延 cur（变量名 None，
    仅供 Set* 归属校验，RegisterEffect 不受限）。"""
    if method == "RegisterEffect":
        a = s.args[0] if s.args else None
        name = str(getattr(a, "id", "")) or ""
        rec = _lookup(st, name) if name else None
        return (rec or st["cur"]), (name if rec is not None else None)
    if recv:
        rec = _lookup(st, recv)
        if rec is not None:
            return rec, recv
    return st["cur"], None


def _new_effect(vid, s, unexplained_ids):
    call = s.values[0]
    lib_created = _kind(_callee_name(call)) == "lib"
    rec = EffectRecord(node_id=vid, origin="create", span=s.line,
                       creation=cv_expr(call), attrs=[], handlers={},
                       register=[], op_info=[], labels=[])
    if lib_created:
        rec.unexplained = Unexplained(
            code="lib_created_effect",
            detail="效果由公共库 helper 创建并装配槽位，静态不可见，槽位语义待依赖确认")
        unexplained_ids.append(vid)
    return rec


def _absorb(rec, s, name):
    """调用语句归属：Set* 要求接收者=所属效果变量（name）；RegisterEffect
    不受限（归属已由 _route 按实参解析）。"""
    recv, method = _call_parts(s)
    if method == "RegisterEffect":
        _register(rec, s, recv)
        return
    if not method or not method.startswith("Set") or recv != name:
        return
    args = [cv_expr(a) for a in s.args]
    span = s.line
    rec.attrs.append(AttrAction(set=method, args=args, span=span))
    if method in _ROLE:
        role = _ROLE[method][0]
        fname = _static_name(args[0]) if args else None
        if fname:
            rec.handlers[role] = f"fn/{fname}"
    elif method == "SetLabel" and args:
        rec.labels.append(LabelAction(target="self", span=span, value=args[0]))
    elif method == "SetLabelObject" and args:
        ref = RefNode(ref_kind="effect", span=span, points_to=args[0],
                      cleared_by=[])
        rec.label_object = ref
        rec.labels.append(LabelAction(target="label_object", span=span,
                                      obj_ref=ref))
    elif method == "SetOperationInfo":
        rec.op_info.append(opinfo(args, span))


def _register(rec, s, recv):
    via = {"c": "c:RegisterEffect", "Duel": "Duel.RegisterEffect",
           "tc": "tc:RegisterEffect"}.get(recv, "other")
    src = s.source if _cls(s) == "Invoke" else (
        s.args[1] if recv == "Duel" and len(s.args) > 1 else None)
    rec.register.append(RegEntry(via=via, span=s.line,
                                 target=cv_expr(src) if src else None))


def _static_name(e):
    """函数引用的静态名（Name/点路径 Field）→ fn 名；动态形态返回 None。"""
    d = to_dict(e)
    if d.get("node") == "Name":
        return d["id"]
    if d.get("node") == "Field":
        obj = d.get("obj")
        base = obj.get("id") if isinstance(obj, dict) \
            and obj.get("node") == "Name" else None
        return f"{base}.{d['name']}" if base else None
    return None


def _derive_view(rec):
    """PhasesView 从 handlers 派生（发动型四槽存在才填，仅视图非存储）。"""
    view, filled = PhasesView(), False
    for vk, role in _VIEW_ORDER:
        ref = rec.handlers.get(role)
        if ref:
            setattr(view, vk, ref)
            filled = True
    rec.view = view if filled else None
