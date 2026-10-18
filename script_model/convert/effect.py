# -*- coding: utf-8 -*-
"""effect — initial_effect 函数体的效果装配（处理函数优先模型的转换规则）。

装配口径（样例 6 张驱动）：
- 效果变量：`local eN=Effect.CreateEffect(c)` 或库 helper 调用
  （aux.Add* 等非 CreateEffect 创建——附 lib_created_effect UNEXPLAINED）；
- 其后 `eN:SetX(args)` 按接收者变量名归入该效果：全部入 attrs（有序不合并）；
  SetCondition/Cost/Target/Operation/Value 按角色进 handlers（fn/ 引用），
  并派生 PhasesView（角色存在才填——仅发动型有完整四槽）；
  SetLabel/SetLabelObject 提升 labels/label_object；SetOperationInfo 提升
  OpInfo（categories 按 BinOp+ 展开、count/target/locations 提取列）；
- c:RegisterEffect(eN) / tc:RegisterEffect(eN) / Duel.RegisterEffect(eN,tp)
  → register（via 按调用形态，target=效果对象之外的实参）。
"""
from script_model.format.base import Unexplained, to_dict
from script_model.lua.parse import dotted_name
from script_model.format.effect import (AttrAction, EffectRecord, PhasesView,
                                        RegEntry)
from script_model.format.refs import LabelAction, OpInfo, RefNode

from .expr import _cls, cv_expr

_ROLE = {"SetCondition": ("condition", "activation_check"),
         "SetCost": ("cost", "cost"), "SetTarget": ("target", "targets"),
         "SetOperation": ("operation", "resolution"),
         "SetValue": ("value", None)}
_VIEW_ORDER = (("activation_check", "condition"), ("cost", "cost"),
               ("targets", "target"), ("resolution", "operation"))


def is_creator(s):
    """`local eN=<创建调用>`：Effect.CreateEffect 或公共库 helper。"""
    if _cls(s) != "LocalAssign" or len(s.values) != 1:
        return None
    v = s.values[0]
    if _cls(v) not in ("Call", "Invoke") or not s.targets:
        return None
    fn = getattr(v, "func", None)
    fid = _tail_name(fn)
    if fid == "CreateEffect" or fid.startswith("aux."):
        return str(s.targets[0].id)
    return None


def _tail_name(fn):
    """调用名的末段：Name.id 或 Index.idx（Name/String）。"""
    if fn is None:
        return ""
    return str(getattr(fn, "id", "") or getattr(fn, "raw", "") or
               getattr(getattr(fn, "idx", None), "id", "") or
               getattr(getattr(fn, "idx", None), "raw", ""))


def assemble(fn_body, unexplained_ids, fn_bodies=None):
    """initial_effect 体 → [EffectRecord]（format 实例列表）。

    fn_bodies={函数名: AST 体}——处理函数体内的 SetOperationInfo 同样提升
    （样例 A/B/C/D 的口径）。"""
    fn_bodies = fn_bodies or {}
    effects, cur = [], None
    for s in fn_body.body:
        vid = is_creator(s)
        if vid is not None:
            cur = _new_effect(vid, s, unexplained_ids)
            effects.append(cur)
        elif cur is not None:
            _absorb(cur, s, unexplained_ids)
    for rec in effects:
        _absorb_opinfo_from_handlers(rec, fn_bodies)
        _derive_view(rec)
        rec.labels = rec.labels or None
        rec.op_info = rec.op_info or None
        rec.register = rec.register or None
    return effects


def _absorb_opinfo_from_handlers(rec, fn_bodies):
    """handlers 引用的处理函数体内的 SetOperationInfo → rec.op_info。"""
    for role, ref in (rec.handlers or {}).items():
        body = fn_bodies.get(ref[3:] if ref.startswith("fn/") else ref)
        if body is None:
            continue
        for st in body.body:
            recv, method = _call_parts(st)
            if recv is not None and method == "SetOperationInfo":
                rec.op_info.append(_opinfo(
                    [cv_expr(a) for a in st.args], st.line))


def _new_effect(vid, s, unexplained_ids):
    call = s.values[0]
    lib_created = "CreateEffect" not in _callee_name(call)
    rec = EffectRecord(node_id=vid, origin="create", span=s.line,
                       creation=cv_expr(call), attrs=[], handlers={},
                       register=[], op_info=[], labels=[])
    if lib_created:
        rec.unexplained = Unexplained(
            code="lib_created_effect",
            detail="效果由公共库 helper 创建并装配槽位，静态不可见；"
                   "槽位语义待依赖确认")
        unexplained_ids.append(vid)
    return rec


def _callee_name(call):
    """创建调用的末段名（CreateEffect / AddRitualProcGreater2…）。"""
    fn = getattr(call, "func", None)
    if fn is not None:
        return str(getattr(fn, "id", ""))
    src = getattr(call, "source", None)
    return str(getattr(call, "id", "")) if src is None else str(
        getattr(call, "id", ""))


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
        rec.op_info.append(_opinfo(args, span))


def _register(rec, s, recv):
    via = {"c": "c:RegisterEffect", "Duel": "Duel.RegisterEffect",
           "tc": "tc:RegisterEffect"}.get(recv, "other")
    target = cv_expr(s.source) if s.source is not None else None
    rec.register.append(RegEntry(via=via, span=s.line, target=target))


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
    view = PhasesView()
    filled = False
    for vk, role in _VIEW_ORDER:
        ref = rec.handlers.get(role)
        if ref:
            setattr(view, vk, ref)
            filled = True
    if filled:
        rec.view = view


def _opinfo(args, span):
    cats = _const_chain(args[1]) if len(args) > 1 else []
    count = args[3] if len(args) > 3 else None
    target = args[4] if len(args) > 4 else None
    locs = _const_name(args[5]) if len(args) > 5 else None
    return OpInfo(args=args, span=span, categories=cats or None, count=count,
                  target=target, locations=[locs] if locs else None)


def _const_chain(e):
    """CATEGORY_A+CATEGORY_B 的和式展开为符号名列表。"""
    d = to_dict(e)
    if d.get("node") == "BinOp" and d.get("op") == "+":
        return _const_chain(d["lhs"]) + _const_chain(d["rhs"])
    if d.get("node") == "ConstRef":
        return [d["name"]]
    return []


def _const_name(e):
    d = to_dict(e)
    return d.get("name") if d.get("node") == "ConstRef" else None

