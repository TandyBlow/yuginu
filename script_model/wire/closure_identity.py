# -*- coding: utf-8 -*-
"""closure_identity — O-IDENT 身份证明（identity_rules_v2 求值+语境证据）。

每条证明的 chain 携带调用语境/绑定链指针，不接受仅凭形参名的判定：
IR-PARAM-HANDLER 须给出 handler 装配调用点（SetCondition/SetCost/…），
IR-PARAM-SELF 须给出首参调用点或 initial 语境（fn role/def+RegisterEffect），
IR-LOCAL-QUERY 须给出绑定赋值点且方法返回角色为 Group，
IR-LIB-NS/TABLE 须给出定义点。
"""
from . import closure_scope, closure_v2

ROLE_PARAM_KINDS = {'e': 'Effect', 'tp': 'Player', 'eg': 'Group',
                    'ep': 'Player', 'ev': 'Event', 're': 'Effect',
                    'r': 'Event', 'rp': 'Player', 'chk': 'Int'}
STD_NAMES = None  # bound from primitive contract
LIB_DOMAINS = ()  # bound from primitive contract (domain fn names)
FILTER_POSITIONS = {}  # 合同声明的过滤器参数位：method -> {arg index}


def bind_primitives(rules):
    """从 primitive 合同绑定身份判定所需的只读上下文。"""
    global STD_NAMES, LIB_DOMAINS, FILTER_POSITIONS
    from .closure_rules import method_of
    STD_NAMES = {e['sig'].split('(')[0]
                 for e in rules.primitives.get('lua_std_primitives', [])}
    LIB_DOMAINS = {e['domain']
                   for e in rules.primitives.get('lib_domain_functions', [])
                   if e.get('domain')}
    FILTER_POSITIONS = {}
    for entry in rules.primitives.get('engine_endpoints', []):
        method = method_of(entry['sig'])
        for index, role in enumerate((entry.get('param_roles') or {}).values()):
            if '函数值' in str(role):
                FILTER_POSITIONS.setdefault(method, set()).add(index)


WIRING_METHODS = ('SetCondition', 'SetCost', 'SetTarget', 'SetOperation',
                  'SetValue', 'SetReplaceCode', 'SetDeclareCost')


def handler_ref(arg):
    """Dotted handler name of a handler-valued expression (Name/Field)."""
    if not isinstance(arg, dict):
        return None
    if arg.get('node') == 'Name':
        return arg.get('id')
    if arg.get('node') == 'Field':
        obj = arg.get('obj') or {}
        if obj.get('node') == 'Name':
            return f"{obj.get('id')}.{arg.get('name')}"
    return None


def _wiring_ptr(row, fn_name):
    """Ptr of the Set* call in this scope that wired fn_name as a handler."""
    doc = closure_v2.doc(row['path'])
    short = fn_name.split('.')[-1]
    for name, fndef in doc['functions'].items():
        body = fndef.get('body', {}).get('body', [])
        for i, stmt in enumerate(body):
            expr = stmt.get('expr') if isinstance(stmt, dict) else None
            if not expr or expr.get('method') not in WIRING_METHODS:
                continue
            args = expr.get('args', [])
            ref = handler_ref(args[0]) if args else None
            if ref and ref.split('.')[-1] == short:
                return f'/functions/{name}/body/body/{i}/expr'
    return None


def _call_sites(row, fn_name):
    """Ptrs that pass the card argument into fn (call site / filter position).

    IR-PARAM-SELF 的 basis 是「各调用点首参均为卡对象」。先按试点口径找直接
    调用/接线点（逐字节保持既有 chain 形状）；一个都没有时，才用加法回退：
    嵌套语句里的调用点，以及把 fn 作为函数值传给合同声明过滤器参数位的调用
    点（该位置的 ABI 在 primitive 合同里写明 Card→bool）。
    """
    short = fn_name.split('.')[-1]
    doc = closure_v2.doc(row['path'])
    direct = _direct_sites(doc, short)
    if direct:
        return direct
    return _widened_sites(doc, short)


def _direct_sites(doc, short):
    """试点口径的直接调用/接线位置（保持既有 chain 形状与截断）。"""
    out = []
    for name, fndef in doc.get('functions', {}).items():
        body = fndef.get('body', {}).get('body', [])
        for i, stmt in enumerate(body):
            expr = stmt.get('expr') if isinstance(stmt, dict) else None
            if isinstance(expr, dict) and expr.get('node') == 'Invoke' and \
                    expr.get('method') in WIRING_METHODS:
                args = expr.get('args', [])
                ref = handler_ref(args[0]) if args else None
                if ref and ref.split('.')[-1] == short:
                    out.append(f'/functions/{name}/body/body/{i}/expr/args/0')
                    continue
            values = stmt.get('values', []) if isinstance(stmt, dict) else []
            for c in [expr] + values:
                if isinstance(c, dict) and c.get('node') == 'Call' and \
                        str((c.get('callee') or {}).get('name') or
                            (c.get('callee') or {}).get('id') or '').endswith(
                                short):
                    out.append(f'/functions/{name}/body/body/{i}')
                    break
    return out[:3]


def _widened_sites(doc, short):
    """加法回退：嵌套语句调用点 + 合同过滤器参数位。"""
    out = []
    for name, fndef in doc.get('functions', {}).items():
        for stmt, ptr in closure_scope.walk(
                fndef.get('body', {}).get('body', []),
                f'/functions/{name}/body/body'):
            expr = stmt.get('expr') if isinstance(stmt, dict) else None
            for node in [expr] + list(stmt.get('values') or []):
                out.extend(_call_hits(node, ptr, short))
                out.extend(_filter_hits(node, ptr, short))
    return out[:3]


def _call_hits(node, ptr, short):
    """节点自身是直接调用/方法引用 → 调用点 ptr 列表。"""
    if not isinstance(node, dict):
        return []
    hits = []
    for key in ('expr', 'values', 'body', 'lhs', 'rhs', 'cond'):
        child = node.get(key)
        if isinstance(child, dict):
            hits.extend(_call_hits(child, ptr, short))
        elif isinstance(child, list):
            for item in child:
                hits.extend(_call_hits(item, ptr, short))
    if node.get('node') == 'Call':
        callee = node.get('callee') or {}
        name = callee.get('name') or callee.get('id') or ''
        if name and str(name).endswith(short):
            hits.append(ptr)
        return hits
    if node.get('node') != 'Invoke':
        return hits
    if node.get('obj'):
        ref = handler_ref(node['obj'])
        if ref and ref.split('.')[-1] == short:
            hits.append(ptr)
    return hits


def _filter_hits(node, ptr, short):
    """函数值落在合同声明的过滤器参数位 → 该参数位就是调用点。"""
    if not isinstance(node, dict):
        return []
    hits = []
    for key in ('expr', 'values', 'body', 'lhs', 'rhs', 'cond'):
        child = node.get(key)
        if isinstance(child, dict):
            hits.extend(_filter_hits(child, ptr, short))
        elif isinstance(child, list):
            for item in child:
                hits.extend(_filter_hits(item, ptr, short))
    if node.get('node') != 'Invoke':
        return hits
    positions = FILTER_POSITIONS.get(node.get('method')) or ()
    for i, arg in enumerate(node.get('args') or []):
        ref = handler_ref(arg)
        if ref and ref.split('.')[-1] == short and i in positions:
            hits.append(f'{ptr}/args/{i}')
    return hits


def _def_ptr(fn_name):
    return f'/functions/{fn_name}'


def prove(row):
    ctx = closure_v2.fn_ctx(row['path'], row['ptr'])
    callee = row.get('callee') or {}
    receiver = callee.get('receiver_lexical')
    if ctx is None:
        return None
    if callee.get('form') == 'chained_call':
        node = closure_v2.try_node(row['path'], row['ptr'])
        obj = node.get('obj', {}) if isinstance(node, dict) else {}
        if obj.get('method') == 'GetHandler':
            return _pack('IR-CHAIN-RECV', 'Card',
                         chain=[row['ptr'] + '/obj', row['ptr']])
        return None
    if receiver is None and callee.get('method') in (STD_NAMES or ()):
        return _pack('IR-LIB-NS', 'EngineNS', chain=[row['ptr']])
    if receiver in ('Auxiliary', 'aux'):
        return _pack('IR-LIB-NS', 'Auxiliary',
                     chain=[row['ptr']])
    if receiver == 'bit':
        return _pack('IR-LIB-TABLE', 'Table', chain=[row['ptr']])
    params = ctx['params']
    fn = ctx['name']
    if receiver in params:
        idx = params.index(receiver)
        if receiver in ROLE_PARAM_KINDS:
            wiring = _wiring_ptr(row, fn)
            if wiring is None:
                return None
            return _pack('IR-PARAM-HANDLER',
                         ROLE_PARAM_KINDS[receiver],
                         chain=[_def_ptr(fn), wiring, row['ptr']])
        if idx == 0 and receiver == 'c':
            sites = _call_sites(row, fn)
            initial = ctx['role'] == 'initial' or \
                fn.endswith('initial_effect') or fn in LIB_DOMAINS
            if not initial and not sites:
                return None
            chain = [_def_ptr(fn)] + sites + [row['ptr']]
            if len(chain) > 4:
                # 链尾必须是用点；截断只能截中间的调用点，不能丢掉 row['ptr']
                chain = chain[:3] + [row['ptr']]
            return _pack('IR-PARAM-SELF', 'Card', chain=chain)
        return _pack('IR-ALIAS', 'Param',
                     chain=[_def_ptr(fn), row['ptr']])
    created = closure_scope.creation_ptr(row['path'], row['ptr'], receiver)
    if created:
        return _pack('IR-LOCAL-CREATE', 'Effect', chain=[created,
                                                              row['ptr']])
    bound = _query_binding(row, fn, receiver)
    if bound:
        return _pack('IR-LOCAL-QUERY', 'Group', chain=[bound,
                                                            row['ptr']])
    if receiver == 'mt':
        return _pack('IR-FIELD-RECV', 'Table', chain=[row['ptr']])
    return None


def _query_binding(row, fn_name, var):
    ctx = closure_v2.fn_ctx(row['path'], f'/functions/{fn_name}')
    if ctx is None:
        return None
    hit = closure_scope.assignment(row['path'], row['ptr'], var)
    if hit is None:
        return None
    ptr, value = hit
    callee = value.get('callee') or {}
    if callee.get('name') in ('SelectMatchingCard', 'GetMatchingGroup'):
        return f'{ptr}/values/0'
    return None


def _pack(rule_id, recv_kind, chain):
    return {'rule_id': rule_id, 'chain': chain, 'recv_kind': recv_kind}


def build(row, rules, versions):
    proof = prove(row)
    if proof is None or proof['rule_id'] not in rules.identity_rules:
        return None
    for inst in row['translation']:
        if inst['obligation'] == 'O-IDENT':
            return {'id': inst['id'], 'obligation': 'O-IDENT',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'identity_proof',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': proof}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}
