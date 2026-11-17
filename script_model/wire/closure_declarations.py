# -*- coding: utf-8 -*-
"""closure_declarations — 声明槽/码册/限制/时长/handler/值表达式记录。"""
from . import closure_scope
from . import closure_v2

CODE_CLASSES = None  # bound by run


def _struct_key(row):
    return f"{row['path']}#{row['ptr']}#O-REPR-STRUCT"


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}


def _arg(node, i=0):
    args = node.get('args', []) or []
    return args[i] if len(args) > i else None


def _arg_fact(row, node, i):
    arg = _arg(node, i)
    if arg is None:
        return {'value_kind': 'lit', 'literal': None, 'const_ref': None,
                'name': None, 'parent_struct': None}
    kind = arg.get('node')
    if kind == 'Lit':
        return {'value_kind': 'lit', 'literal': arg.get('value'),
                'const_ref': None, 'name': None, 'parent_struct': None}
    return {'value_kind': 'const_ref' if kind == 'ConstRef' else
            ('name' if kind == 'Name' else 'expr'),
            'literal': None, 'const_ref': arg.get('name')
            if kind == 'ConstRef' else None, 'name': arg.get('id')
            if kind == 'Name' else None,
            'parent_struct': {'key': _struct_key(row),
                              'slot_ptr': f"{row['ptr']}/args/{i}"}}


def _deps_for(fact):
    return ([{'kind': 'instance', 'key': fact['parent_struct']['key'],
              'domain_ref': None, 'primitive_id': None}]
            if fact.get('parent_struct') else [])


def decl_slot(row, node, rules, versions):
    role = rules.set_role(row['callee']['method'])
    if role is None:
        return None
    fact = _arg_fact(row, node, 0)
    var = (row['callee'] or {}).get('receiver_lexical')
    binding = closure_v2.creation_ptr(row['path'], row['function'], var) \
        if var else None
    payload = {'role': role, 'effect_binding': binding, 'arg': fact}
    for inst in row['translation']:
        if inst['obligation'] == 'O-DECL-ATTR':
            return {'id': inst['id'], 'obligation': 'O-DECL-ATTR',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'decl_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': _deps_for(fact),
                    'contract_versions': versions}
    return None


def _span(row):
    span = row.get('span')
    return span if isinstance(span, int) else 0


def _binding_spans(path, fn, var, rows):
    """该函数里 var ← Effect.CreateEffect(...) 的绑定 → [(行, 指针)]（按行排序）。

    同一名字可被复用，所以要保留全部绑定；**是不是同一次绑定**由 `_binding_at`
    在使用点各自算「最近且词法可见」的那个创建点来决定（见 `_same_binding`）。
    """
    spans = []
    for (row_path, ptr), other in rows.items():
        if row_path != path or other.get('function') != fn:
            continue
        method = (other.get('callee') or {}).get('method')
        if method not in ('CreateEffect', 'Clone') or not ptr.endswith('/values/0'):
            continue
        stmt = closure_v2.try_node(path, ptr[:-len('/values/0')])
        if not isinstance(stmt, dict):
            continue
        names = stmt.get('names') or [
            target.get('id') or target.get('name')
            for target in (stmt.get('targets') or []) if isinstance(target, dict)]
        if var in names and _span(other):
            spans.append((_span(other), ptr))
    return sorted(spans)


def _binding_at(spans, use_ptr, span):
    """使用点上 `var` 的最近绑定 → 创建点指针（要求词法可见），否则 None。

    只按行号取最近创建会把 `if` 另一个分支里的 `local e1=Effect.CreateEffect()`
    借给本分支的 `e1:SetCode(...)`：可见性由指针的块嵌套判断。
    """
    found = [(bound, ptr) for bound, ptr in spans
             if bound <= span and closure_scope.visible_at(ptr, use_ptr)]
    return found[-1][1] if found else None


def _same_binding(row, other, spans):
    """两个使用点是否处在**同一次** var 绑定下（各自最近且可见的创建点相同）。"""
    if _span(other) == 0 or _span(row) == 0:
        return False
    here = _binding_at(spans, row['ptr'], _span(row))
    there = _binding_at(spans, other['ptr'], _span(other))
    return here is not None and here == there


def _const_chain(node, out):
    if node.get('node') == 'ConstRef':
        out.append(node.get('name'))
    elif node.get('node') == 'BinOp' and node.get('op') == '+':
        _const_chain(node.get('lhs'), out)
        _const_chain(node.get('rhs'), out)


def code_slot(row, node, rows, rules, versions):
    var = (row['callee'] or {}).get('receiver_lexical')
    code_arg = _arg(node, 0)
    code = code_arg.get('name') if code_arg and code_arg.get('node') == \
        'ConstRef' else None
    if code is None:
        return None
    effect_type = None
    type_span = None
    ctx_flags = {'range': None, 'target_range': None, 'property_flags': []}
    spans = _binding_spans(row['path'], row['function'], var, rows)
    for (path, ptr), other in rows.items():
        if path != row['path'] or other.get('function') != row['function']:
            continue
        method = (other.get('callee') or {}).get('method')
        recv = (other.get('callee') or {}).get('receiver_lexical')
        if recv != var or method not in ('SetType', 'SetRange',
                                         'SetTargetRange', 'SetProperty'):
            continue
        # 同名局部变量可被复用：只认最近一次 CreateEffect 之后的属性行
        if not _same_binding(row, other, spans):
            continue
        other_node = closure_v2.try_node(path, ptr)
        consts = []
        _const_chain(_arg(other_node, 0), consts)
        if method == 'SetType':
            # 同一绑定内多行 SetType 时取离 SetCode 最近的一行（与遍历顺序无关）
            if type_span is None or _span(other) >= type_span:
                effect_type = '+'.join(consts)
                type_span = _span(other)
        elif method == 'SetRange':
            ctx_flags['range'] = consts[0] if consts else None
        elif method == 'SetTargetRange':
            ctx_flags['target_range'] = f'{consts[0]}|{consts[1]}' \
                if len(consts) >= 2 else None
        else:
            ctx_flags['property_flags'] = consts
    if effect_type is None or rules.code_class(effect_type, code) is None:
        return None
    payload = {'effect_type': effect_type, 'code': code,
               'code_class': rules.code_class(effect_type, code),
               'assembly_ctx': ctx_flags}
    for inst in row['translation']:
        if inst['obligation'] == 'O-TRIGGER':
            return {'id': inst['id'], 'obligation': 'O-TRIGGER',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'code_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None


def limit_slot(row, node, rules, versions):
    count_arg = _arg(node, 0)
    if not count_arg or count_arg.get('node') != 'Lit':
        return None
    code_arg = _arg(node, 1)
    flags, code_expr = [], None
    if code_arg is not None:
        consts = []
        _const_chain(code_arg, consts)
        flags = [c for c in consts if c.startswith('EFFECT_COUNT_CODE')]
        code_expr = {'value_kind': 'const_ref' if code_arg.get('node') ==
                     'ConstRef' else 'expr', 'const_ref': consts[0]
                     if code_arg.get('node') == 'ConstRef' else None,
                     'ptr': f"{row['ptr']}/args/1"}
    payload = {'count': count_arg.get('value'), 'code_expr': code_expr,
               'scope_flags': flags}
    for inst in row['translation']:
        if inst['obligation'] == 'O-LIMIT':
            return {'id': inst['id'], 'obligation': 'O-LIMIT',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'limit_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None


def duration_slot(row, node, rules, versions):
    mask_arg = _arg(node, 0)
    members = []
    _const_chain(mask_arg, members)
    if not members:
        return None
    count_arg = _arg(node, 1)
    payload = {'mask_members': members,
               'count': count_arg.get('value') if count_arg else None}
    for inst in row['translation']:
        if inst['obligation'] == 'O-DURATION':
            return {'id': inst['id'], 'obligation': 'O-DURATION',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'duration_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None
