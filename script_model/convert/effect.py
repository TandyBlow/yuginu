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

from .creator import (_register, _unresolved_register, _callee_name, _kind,
                      is_creator)
from .expr import (_LOOP_KINDS, _blocks, _call_parts, _cls, _loop_vars,
                   cv_expr)
from .opinfo import lift, opinfo

_UNBOUND = object()   # 作用域未命中（区别于命中 None=被非效果局部绑定遮蔽）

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
          "scopes": [{}], "used": set()}
    _block(st, fn_body)
    for rec in st["effects"]:
        lift(rec, st["fns"])
        _derive_view(rec)
        rec.labels = rec.labels or None
        rec.op_info = rec.op_info or None
        rec.register = rec.register or None
    return st["effects"]


def _block(st, body, pre=None):
    """块遍历：进块压作用域（pre=循环变量遮蔽）、出块弹出；普通 local 按
    右值登记（Name→别名/遮蔽）、LocalFunction 登记遮蔽；If/循环子块按源序
    递归（expr._blocks）。"""
    st["scopes"].append(dict(pre) if pre else {})
    for s in body.body:
        vid = is_creator(s)
        if vid is not None:
            _create(st, vid, s)
            continue
        k = _cls(s)
        if k == "LocalAssign":
            pair = len(s.values) == len(s.targets)
            for i, t in enumerate(s.targets):
                _bind(st, t, s.values[i] if pair else None)
        elif k == "LocalFunction":
            _bind(st, s.name)
        recv, method = _call_parts(s)
        rec, name = _route(st, s, recv, method)
        if rec is not None:
            _absorb(rec, s, name)
        elif method == "RegisterEffect":
            _unresolved_register(st, s)
        var_pre = _loop_vars(s) if k in _LOOP_KINDS else None
        for b in _blocks(s):
            _block(st, b, var_pre)
    st["scopes"].pop()


def _bind(st, t, v=None):
    """局部绑定登记：右值为 Name 且解析到效果记录 → 记为同一记录的别名；
    否则记遮蔽标记（值 None），本块内同名效果变量不可见。"""
    name = getattr(t, "id", None)
    if not name:
        return
    hit = _lookup(st, str(v.id)) if v is not None and _cls(v) == "Name" \
        else _UNBOUND
    st["scopes"][-1][str(name)] = hit if hit is not _UNBOUND else None


def _lookup(st, name):
    """效果变量由内向外解析；命中返回记录或 None（非效果绑定遮蔽），
    未命中返回 _UNBOUND 哨兵。"""
    for sc in reversed(st["scopes"]):
        if name in sc:
            return sc[name]
    return _UNBOUND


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


def _route(st, s, recv, method):
    """归属 → (记录或None, 作用域变量名或None)。RegisterEffect 只看效果
    实参（接收者绑定无关），被遮蔽、动态形态、函数外效果均视为未解析，
    注册丢弃；其余 Set* 按接收者（None=被非效果绑定遮蔽，不归属）。"""
    if method == "RegisterEffect":
        a = s.args[0] if s.args else None
        name = str(getattr(a, "id", "")) or ""
        if name:
            hit = _lookup(st, name)
            if hit is not None and hit is not _UNBOUND:
                return hit, name
        return None, None
    if recv:
        hit = _lookup(st, recv)
        if hit is not _UNBOUND:
            return hit, recv
    return None, None


def _new_effect(vid, s, unexplained_ids):
    call = s.values[0]
    path = _callee_name(call)
    rec = EffectRecord(node_id=vid, origin="global_effect"
                       if path.endswith("GlobalEffect") else "create",
                       span=s.line, creation=cv_expr(call), attrs=[],
                       handlers={}, register=[], op_info=[], labels=[])
    if _kind(path) == "lib":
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
