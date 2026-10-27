# -*- coding: utf-8 -*-
"""分类器 v3（§五.1 拆分后）：语境感知、显式集合、义务守恒。

classify(call, receiver_lexical, evidence) 返回 {primary_class, roles[],
identity, evidence_req, obligations, arg_evidence}；义务由
rules_obligations.compute_obligations 统一守恒计算（类∪角色∪身份∪候选，
任何分支不覆盖）。身份先排除错误对象语义（proven_group 的 Clone 是组
操作不是效果克隆），再判候选；needs_review 强制开放语义缺口义务。
"""
from rules_classes import _cardish, _duel, _effect
from rules_obligations import compute_obligations


def call_info(node):
    """(form, root, method)：Call 读 callee，Invoke 读 obj/method。"""
    if node.get("node") == "Invoke":
        obj = node.get("obj") or {}
        if obj.get("node") == "Name":
            return "field", obj.get("id"), node.get("method")
        if obj.get("node") == "Field":
            return "field", None, node.get("method")
        if obj.get("node") in ("Call", "Invoke"):
            return "chained_call", None, node.get("method")
        return "other", None, node.get("method")
    callee = node.get("callee") or {}
    if callee.get("node") == "Field":
        obj = callee.get("obj") or {}
        root = obj.get("id") if obj.get("node") == "Name" else None
        return "field", root, callee.get("name")
    if callee.get("node") == "Name":
        return "name", None, callee.get("id")
    if callee.get("node") in ("Call", "Invoke"):
        return "chained_call", None, None
    if callee.get("node") == "DynIndex":
        return "dynindex", None, None
    return "other", None, None


def classify(call, receiver_lexical, evidence):
    callee = call.get("callee") or {}
    if call.get("node") == "Invoke":
        obj = call.get("obj") or {}
        callee = {"node": "Field", "obj": obj, "name": call.get("method")}
        if obj.get("node") == "Name":
            receiver_lexical = obj.get("id")
    method = callee.get("name") if callee.get("node") == "Field" else \
        callee.get("id") if callee.get("node") == "Name" else None
    form = ("name" if callee.get("node") == "Name"
            else "chained_call" if callee.get("node") in ("Call", "Invoke")
            else "dynindex" if callee.get("node") == "DynIndex"
            else "field" if callee.get("node") == "Field" else "other")
    out = {"primary_class": None, "roles": [], "arg_evidence": {},
           "identity": {"status": evidence, "candidates": [],
                        "object_type": None},
           "evidence_req": "receiver_identity", "obligations": []}
    if form == "name":
        out.update(primary_class="name_call", roles=["helper_dependency"],
                   evidence_req="target_function_proof")
    elif form in ("chained_call", "dynindex"):
        out.update(primary_class="chained_call" if form == "chained_call"
                   else "dynamic_call", roles=["unresolved"])
    elif form != "field":
        out.update(primary_class="unresolved_receiver", roles=["unresolved"])
    elif evidence == "proven_duel":
        return _duel(call, method, out)
    elif evidence == "proven_effect":
        return _effect(call, method, out)
    elif evidence == "proven_aux":
        out["identity"].update(status="proven", object_type="Auxiliary")
        out["evidence_req"] = "static_aux"
        if method == "Stringid":
            out.update(primary_class="text_only", roles=["text"])
        else:
            out.update(primary_class="helper_call",
                       roles=["helper_dependency"])
    else:
        return _cardish(call, method, evidence, out)
    out["obligations"] = compute_obligations(out["primary_class"],
                                             out["roles"],
                                             out["identity"]["status"],
                                             out["identity"]["candidates"])
    return out


