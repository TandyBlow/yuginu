# -*- coding: utf-8 -*-
"""closure_rules — 判据表/原语合同/声明角色装载与查表。

码册 (effect_type, code)→class；method→原语条目（含 domain 分派）；
SET_ROLE 冻结表；豁免与身份规则元数据。全部只读冻结合同。
"""
from .completeness_rules import SET_ROLE


def method_of(sig):
    name = sig.split('(')[0]
    for sep in (':', '.'):
        if sep in name:
            return name.rsplit(sep, 1)[-1]
    return name


ENGINE_NAMESPACES = ('Duel', 'Effect', 'Card', 'Group', 'Auxiliary')


def receiver_ok(entry, callee):
    """同名方法分属不同命名空间时，按合同签名限定接收者（Q10/Q8 碰撞）。"""
    head = (entry.get('sig') or '').split('(')[0]
    if '.' not in head:
        return True
    ns = head.rsplit('.', 1)[0]
    if ns not in ENGINE_NAMESPACES:
        return True
    # Card/Group 是实例方法（源码 c:IsAbleToGrave()），接收者不是命名空间。
    if ns in ('Card', 'Group'):
        return True
    recv = (callee or {}).get('receiver_lexical')
    if recv is None:
        return False
    if ns == 'Auxiliary':
        return recv in ('aux', 'Auxiliary')
    return recv == ns


class Rules:
    def __init__(self, contract):
        self.criteria = contract['criteria.json']
        self.primitives = contract['primitive_contract.json']
        self.fields = contract['field_contract.json']
        self.code_roster = {(e['effect_type'], e['code']): e['class']
                            for e in self.criteria['code_roster']}
        self.exemptions = {e['basis_id']: e
                           for e in self.criteria['exemptions']}
        self.identity_rules = {r['id']: r
                               for r in self.criteria['identity_rules_v2']}
        self.by_method = {}
        for section in ('engine_endpoints', 'lib_domain_functions',
                        'lib_refs_non_domain', 'lua_std_primitives'):
            for entry in self.primitives.get(section, []):
                self.by_method[method_of(entry['sig'])] = entry
        self.versions = {
            'criteria': self.criteria['version'],
            'primitives': self.primitives['version'],
            'fields': self.fields['version'],
            'roster_sha256': None}

    def set_role(self, method):
        return SET_ROLE.get(method)

    def code_class(self, effect_type, code):
        return self.code_roster.get((effect_type, code))

    def primitive(self, method):
        return self.by_method.get(method)

    def exemption(self, basis_id):
        return self.exemptions.get(basis_id)
