# -*- coding: utf-8 -*-
"""effect — initial_effect 效果装配：效果变量=CreateEffect/库 helper 创建
（后者附 lib_created_effect UNEXPLAINED）；块结构展平（源序）后调用按接收者
变量归属；SetX 进 attrs/五类角色进 handlers 派生 PhasesView；SetLabel
(SetObject) 提升 labels/label_object；SetOperationInfo 提升 OpInfo；
RegisterEffect → register。效果建模含非 initial 顶层函数（@函数名 后缀）。
"""
from script_model.format.base import Unexplained, to_dict
from script_model.format.effect import (AttrAction, EffectRecord, PhasesView,
                                        RegEntry)
from script_model.format.refs import LabelAction, RefNode
from script_model.lua.parse import dotted_name

from .expr import _call_parts, _cls, cv_expr
from .opinfo import lift, opinfo

_ROLE = {"SetCondition": ("condition", "activation_check"),
         "SetCost": ("cost", "cost"), "SetTarget": ("target", "targets"),
         "SetOperation": ("operation", "resolution"),
         "SetValue": ("value", None)}
_VIEW_ORDER = (("activation_check", "condition"), ("cost", "cost"),
               ("targets", "target"), ("resolution", "operation"))


def is_creator(s):
    """`local eN=<创建调用>`：…CreateEffect 或公共库 helper（aux.* 点路径）。"""
    if _cls(s) != "LocalAssign" or len(s.values) != 1 or not s.targets:
        return None
    v = s.values[0]
    if _cls(v) not in ("Call", "Invoke"):
        return None
    return str(s.targets[0].id) if _creator_kind(_callee_name(v)) else None


def _creator_kind(path):
    """创建调用分类：engine=…CreateEffect；lib=公共库 helper（aux.*）。"""
    if path.rsplit(".", 1)[-1] == "CreateEffect":
        return "engine"
    return "lib" if path.startswith("aux.") else None


def _tail_name(fn):
    """调用名的末段：Name.id 或 Index.idx（Name/String）。"""
    idx = getattr(fn, "idx", None)
    return str(getattr(fn, "id", "") or getattr(fn, "raw", "") or
               getattr(idx, "id", "") or getattr(idx, "raw", ""))


def assemble(fn_body, unexplained_ids, fn_bodies=None):
    """initial_effect 体 → [EffectRecord]；创建后调用按接收者变量经
    effects_by_id 归属（未知顺延 cur）；处理函数体内 SetOperationInfo 同提升。"""
    fn_bodies = fn_bodies or {}
    effects, by_id, cur = [], {}, None
    for s in _walk(fn_body):
        vid = is_creator(s)
        if vid is not None:
            cur = _new_effect(vid, s, unexplained_ids)
            effects.append(cur)
            by_id[vid] = cur
            continue
        recv = _call_parts(s)[0]
        rec = by_id.get(recv) or cur
        if rec is not None:
            _absorb(rec, s, unexplained_ids)
    for rec in effects:
        lift(rec, fn_bodies)
        _derive_view(rec)
        rec.labels = rec.labels or None
        rec.op_info = rec.op_info or None
        rec.register = rec.register or None
    return effects


def _walk(body):
    """块内语句展平（源序）：If 含 elseif/else 链、循环/Do 深入；函数体不深入。"""
    for s in body.body:
        yield s
        for b in _blocks(s):
            yield from _walk(b)


def _blocks(s):
    """s 的嵌套块序列：If 为 test 块→elseif 链→else 块；循环/Do 取 body。"""
    k = _cls(s)
    if k in ("Do", "While", "For", "Forin"):
        return [s.body]
    if k != "If":
        return []
    out, o = [s.body], s.orelse
    while o is not None:
        out.append(o)
        o = None if _cls(o) == "Block" else o.orelse
    return out


def _new_effect(vid, s, unexplained_ids):
    call = s.values[0]
    lib_created = _creator_kind(_callee_name(call)) == "lib"
    rec = EffectRecord(node_id=vid, origin="create", span=s.line,
                       creation=cv_expr(call), attrs=[], handlers={},
                       register=[], op_info=[], labels=[])
    if lib_created:
        rec.unexplained = Unexplained(
            code="lib_created_effect",
            detail="效果由公共库 helper 创建并装配槽位，静态不可见，槽位语义待依赖确认")
        unexplained_ids.append(vid)
    return rec


def _callee_name(call):
    """被调名完整点路径（Effect.CreateEffect / aux.AddRitualProcGreater2…）。"""
    return dotted_name(getattr(call, "func", None)) or ""


def _call_parts(n):
    """统一取 (接收者点路径或None, 方法末段名)：a:b(...) 与 a.b(...) 两形态。"""
    if _cls(n) == "Invoke":
        return dotted_name(n.source), str(getattr(n.func, "id", ""))
    if _cls(n) == "Call":
        fn = n.func
        if _cls(fn) == "Index":
            return dotted_name(fn.value), _tail_name(fn)
        return None, _tail_name(fn)
    return None, None


def _absorb(rec, s, unexplained_ids):
    """调用语句归属：接收者=效果变量的 Set*/RegisterEffect/提升调用。"""
    recv, method = _call_parts(s)
    if method == "RegisterEffect":
        _register(rec, s, recv)
        return
    if not method or not method.startswith("Set") or recv != rec.node_id:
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

