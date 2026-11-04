# -*- coding: utf-8 -*-
"""completeness_branches — 分类分支：Duel/Effect/Cardish 身份判定规则。"""
from .completeness_rules import (CARD_MUTATION, CARD_SELECT, CARD_SIDE_SET,
                                 DUEL_ACTION, DUEL_CHAIN_METADATA,
                                 DUEL_FLAG_SYSTEM, DUEL_HINT,
                                 DUEL_NEEDS_REVIEW, DUEL_PLAYER_INPUT,
                                 DUEL_QUERY, EFFECT_CLONE, GROUP_MUTATION,
                                 GROUP_QUERY, LIFECYCLE, SET_DECL, SET_ROLE,
                                 WIRED, compute_obligations)


def _const_arg(call, index):
    args = call.get("args") or []
    if len(args) > index and isinstance(args[index], dict):
        node = args[index]
        if node.get("node") == "ConstRef":
            return node.get("name")
        return f"<{node.get('node')}>"
    return None


def _duel(call, method, out):
    out["identity"].update(status="proven", object_type="Duel")
    out["evidence_req"] = "static_duel"
    if method in WIRED:
        out.update(primary_class="wired_action", roles=["action"])
    elif method in ("RegisterEffect", "RegisterFlagEffect"):
        out.update(primary_class="registration",
                   roles=["registration_lifecycle"])
    elif method in DUEL_ACTION:
        out.update(primary_class="action_candidate", roles=["action"])
    elif method in DUEL_PLAYER_INPUT:
        out.update(primary_class="interaction_select", roles=["player_input"])
    elif method in DUEL_HINT:
        out.update(primary_class="interaction_hint", roles=["hint"])
    elif method == "GetChainInfo":
        const = _const_arg(call, 1)
        out["arg_evidence"]["info_type"] = const
        out.update(primary_class="chain_metadata",
                   roles=[f"chain_info:{const}"])
    elif method in DUEL_CHAIN_METADATA:
        out.update(primary_class="chain_metadata", roles=["chain_metadata"])
    elif method in DUEL_FLAG_SYSTEM:
        out.update(primary_class="flag_metadata", roles=["flag_metadata"])
    elif method in DUEL_QUERY:
        out.update(primary_class="interaction_query", roles=["query"])
    else:
        out.update(primary_class="needs_review", roles=["unclassified"])
    if method == "SetCode":
        out["arg_evidence"]["effect_code"] = _const_arg(call, 0)
    out["obligations"] = compute_obligations(out["primary_class"],
                                             out["roles"],
                                             out["identity"]["status"],
                                             out["identity"]["candidates"])
    return out


def _effect(call, method, out):
    out["identity"].update(status="proven", object_type="Effect")
    out["evidence_req"] = "creation_binding"
    if method in ("CreateEffect", "GlobalEffect"):
        out.update(primary_class="registration", roles=["creation"])
    elif method in ("Clone", "CopyEffect"):
        out.update(primary_class="registration", roles=["clone"])
    elif method in SET_DECL:
        role = SET_ROLE[method]
        out.update(primary_class="declaration_surface", roles=[role])
        if method == "SetCode":
            out["arg_evidence"]["effect_code"] = _const_arg(call, 0)
    elif method in LIFECYCLE:
        out.update(primary_class="registration",
                   roles=["registration_lifecycle"])
    else:
        out.update(primary_class="needs_review", roles=["unclassified"])
    out["obligations"] = compute_obligations(out["primary_class"],
                                             out["roles"],
                                             out["identity"]["status"],
                                             out["identity"]["candidates"])
    return out


def _cardish(call, method, evidence, out):
    if evidence == "proven_card":
        out["identity"].update(status="proven", object_type="Card")
    elif evidence == "proven_group":
        out["identity"].update(status="proven", object_type="Group")
    else:
        out["identity"].update(status="unproven",
                               candidates=_candidates(method))
    if method in SET_DECL:
        role = SET_ROLE[method]
        if evidence == "unproven":
            out.update(primary_class="identity_unproven", roles=[role])
        else:
            out.update(primary_class="declaration_surface", roles=[role])
        if method == "SetCode":
            out["arg_evidence"]["effect_code"] = _const_arg(call, 0)
    elif method in EFFECT_CLONE or method in LIFECYCLE:
        if evidence == "proven_group":
            out.update(primary_class="group_operation", roles=["group_clone"])
        elif evidence == "unproven":
            out.update(primary_class="identity_unproven",
                       roles=["registration_lifecycle"])
        else:
            out.update(primary_class="registration",
                       roles=["registration_lifecycle"])
    elif evidence == "proven_card":
        if method in CARD_MUTATION or method in CARD_SIDE_SET:
            out.update(primary_class="card_mutation", roles=["action"])
        elif method in CARD_SELECT:
            out.update(primary_class="interaction_select",
                       roles=["player_input"])
        else:
            out.update(primary_class="needs_review", roles=["unclassified"])
    elif evidence == "proven_group":
        if method in GROUP_QUERY:
            out.update(primary_class="interaction_query", roles=["query"])
        elif method in GROUP_MUTATION or method in CARD_SELECT:
            out.update(primary_class="group_operation",
                       roles=["group_operation"])
        else:
            out.update(primary_class="needs_review", roles=["unclassified"])
    else:
        out.update(primary_class="identity_unproven", roles=["unresolved"])
    out["obligations"] = compute_obligations(out["primary_class"],
                                             out["roles"],
                                             out["identity"]["status"],
                                             out["identity"]["candidates"])
    return out


def _candidates(method):
    if method in EFFECT_CLONE or method in LIFECYCLE:
        return ["registration", "card_mutation", "group_operation"]
    if method in CARD_SIDE_SET:
        return ["declaration_surface", "card_mutation"]
    if method in SET_DECL:
        return ["declaration_surface"]
    return ["interaction_query", "card_mutation", "helper_call"]
