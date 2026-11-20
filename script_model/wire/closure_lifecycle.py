# -*- coding: utf-8 -*-
"""closure_lifecycle — O-REG 生命周期记录（V2 调用行取证，反自引）。"""
from . import closure_lifecycle_lib as lib
from . import closure_scope, closure_v2
from .closure_rules import SET_ROLE

DECL_METHODS = {m for m, r in SET_ROLE.items()
                if r.startswith(('effect_', 'handler_'))}
CREATE_METHODS = ('CreateEffect', 'GlobalEffect', 'Clone')


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}


def _effect_var(row, node):
    """Effect-object variable this row manipulates (create target or arg)."""
    if (row['callee'] or {}).get('method') in CREATE_METHODS:
        stmt = closure_v2.try_node(row['path'],
                                   row['ptr'].rsplit('/values/', 1)[0])
        targets = stmt.get('targets', []) if isinstance(stmt, dict) else []
        return targets[0].get('id') if targets else None
    arg = (node.get('args') or [None])[0]
    return arg.get('id') if isinstance(arg, dict) else None


def _binding_of(row, ptr, var):
    """`ptr` 处 `var` 的最近绑定（返回 LocalAssign 语句 ptr），没有则 None。"""
    if not var or not ptr.startswith('/functions/'):
        return None
    hit = closure_scope.assignment(row['path'], ptr, var)
    return hit[0] if hit else None


def _record(row, rows, var, ledger_ptr, creation_hint=None):
    """一条生命周期记录：创建点、装配清单、注册语句，三者必须属**同一次绑定**。

    同名局部在函数里常有多次绑定（不同分支各建一个 `e1`）。只按名字在整函数里找，
    会把别处的创建点、别处的 `SetCode`、别处的 `RegisterEffect` 拼到这条记录上——
    实测 `script/c11136371.lua` 的注册记录就指到了另一个 `e1` 的创建点。
    """
    fn = row['function']
    origin, lib_ptr = 'local_create', None
    creation = None
    if creation_hint:
        # /effects/N 行：冻结总账自己指明创建点（source_candidates[0]），
        # 仍需在源码里证明它确实新建了效果对象（`clone-creation-identity-v1.md`）。
        node = closure_v2.try_node(row['path'], creation_hint)
        if closure_scope.proven_creation(row['path'], creation_hint, node):
            creation = creation_hint
        else:
            alt = (lib.library_creation_at(row['path'], creation_hint)
                   or lib.library_creation_via_clone(row['path'],
                                                     creation_hint))
            creation, lib_ptr = alt if alt else (None, None)
            if alt:
                origin = 'library_return'
    elif var and row['ptr'].startswith('/functions/'):
        creation = closure_scope.creation_ptr(row['path'], row['ptr'], var)
        if creation is None:
            alt = (lib.library_creation(row['path'], row['ptr'], var)
                   or lib.library_creation_via_clone(row['path'], row['ptr']))
            creation, lib_ptr = alt if alt else (None, None)
            if alt:
                origin = 'library_return'
    else:
        creation = (closure_v2.creation_ptr(row['path'], fn, var) or
                    closure_scope.creation_ptr_unique(row['path'], fn, var))             if var else None
    if creation is None:
        return None
    creation_stmt = creation[:-len('/values/0')]         if creation.endswith('/values/0') else creation
    creation_node = closure_v2.try_node(row['path'], creation) or {}
    via_clone = ((creation_node.get('node') == 'Invoke'
                  and creation_node.get('method') == 'Clone')
                 or (creation_node.get('node') == 'Call'
                     and ((creation_node.get('callee') or {}).get('name')
                          or '').split('.')[-1] == 'Clone'))
    assembly, registration = [], {'call_ptr': None, 'receiver_kind': None,
                                  'arg_ptr': None}
    grant_refs = []
    for (path, ptr), other in rows.items():
        if path != row['path'] or other.get('function') != fn:
            continue
        method = (other.get('callee') or {}).get('method')
        if method in DECL_METHODS:
            # 装配方法的接收者必须是这个变量，且落在同一次绑定里
            if (other.get('callee') or {}).get('receiver_lexical') != var:
                continue
            if _binding_of(row, ptr, var) != creation_stmt:
                continue
            assembly.append(f'{path}#{ptr}#O-DECL-ATTR')
        elif method == 'RegisterEffect':
            # 注册语句的接收者是卡/玩家，效果对象在**实参**里
            other_node = closure_v2.try_node(path, ptr)
            arg = (other_node.get('args') or [{}])[0] if other_node else {}
            if arg.get('id') != var:
                continue
            if _binding_of(row, ptr, var) != creation_stmt:
                continue
            registration = {'call_ptr': ptr, 'receiver_kind': 'Card',
                            'arg_ptr': f'{ptr}/args/0'}
        elif method == 'SetLabelObject':
            other_node = closure_v2.try_node(path, ptr)
            arg = (other_node.get('args') or [{}])[0] if other_node else {}
            if arg.get('id') == var and \
                    _binding_of(row, ptr, var) == creation_stmt:
                grant_refs.append(ptr)
    lib_owner, lib_registered = None, False
    if origin == 'library_return' and lib_ptr and not via_clone:
        life = lib.library_lifecycle(lib_ptr)
        if life is not None:
            lib_assembly = [f'{key}#O-DECL-ATTR'
                            for key in life.get('assembly') or []]
            if lib_assembly:
                assembly.extend(lib_assembly)
                lib_owner = life.get('var')
            if not registration['call_ptr'] and life.get('registration'):
                reg = life['registration']
                registration = {'call_ptr': f'{life["path"]}#{reg}',
                                'receiver_kind': 'Card',
                                'arg_ptr': f'{life["path"]}#{reg}/args/0'}
                lib_owner = life.get('var')
                lib_registered = True
    reason = '同一次绑定的创建点'
    if origin == 'library_return':
        base = (lib_ptr or '').split('#')[0]
        if via_clone:
            reason = f'Clone 自库返回效果（{base}）'
        elif lib_registered:
            reason = f'库函数内创建并注册（{base}）'
        elif lib_owner:
            reason = f'库函数内创建并装配（{base}）'
        else:
            reason = f'库函数返回创建点（{base}）'
    elif via_clone:
        reason = '同一次绑定的 Clone 创建点（无独立装配）'
    elif not registration['call_ptr']:
        reason = '同一次绑定的创建点（无直接注册）'
    return {
        'creation': {'call_ptr': creation, 'owner_kind': 'Card',
                     'origin': origin, 'lib_creation_ptr': lib_ptr,
                     'source_candidates': [{'ptr': creation,
                                            'verdict': 'used',
                                            'reason': reason}]},
        'assembly': sorted(set(assembly)),
        'registration': registration if registration['call_ptr'] else None,
        'runtime_context': {'owner': var, 'range': None,
                            'lib_owner': lib_owner,
                            'grant_refs': sorted(set(grant_refs))},
        'source_ledger_refs': ([{'ledger_ptr': ledger_ptr}]
                               if ledger_ptr else [])}


def _fn_of_creation(path, creation, rows, span=None):
    """创建点所属函数：有 span 时按 span 精确匹配（同形创建点不串行）。

    多张卡把 `local e1..e7=Effect.CreateEffect(c)` 写成完全相同的表达式，
    只比节点会把无 scope 的 /effects/N 行认到错的函数；span（源行/节点号）
    把歧义消掉。
    """
    fallback = None
    for (path2, ptr), other in rows.items():
        if path2 != path or (other.get('callee') or {}).get('method') \
                not in CREATE_METHODS:
            continue
        if closure_v2.try_node(path, ptr) != creation:
            continue
        if span is not None:
            if other.get('span') == span:
                return other.get('function')
            continue
        if fallback is None:
            fallback = other.get('function')
    return fallback


def build(row, rows, versions):
    node = closure_v2.try_node(row['path'], row['ptr'])
    if not isinstance(node, dict):
        return None
    ledger_ptr = row['ptr'] if row['ptr'].startswith('/effects/') else None
    if ledger_ptr:
        raw = node.get('node_id') or ''
        var, _, scope = raw.partition('@')
        # 总账用 `e1#2` / `e1#3` 区分同名效果变量；Lua 标识符不含 `#`，去掉后缀即源码名
        var = var.split('#')[0] or None
        if scope:
            fn = next((name for name in closure_v2.doc(row['path'])
                       ['functions'] if name.endswith('.' + scope)
                       or name == scope), None)
        else:
            fn = _fn_of_creation(row['path'], node.get('creation'), rows,
                                 node.get('span'))
        if fn is None:
            hint0 = (row.get('source_candidates') or [None])[0]
            if isinstance(hint0, str) and hint0.startswith('/functions/'):
                fn = hint0.split('/')[2]
        row = dict(row)
        row['function'] = fn
    else:
        var = _effect_var(row, node)
    hint = None
    if ledger_ptr:
        candidates = row.get('source_candidates') or []
        hint = candidates[0] if candidates else None
    payload = _record(row, rows, var, ledger_ptr, creation_hint=hint)
    if payload is None:
        return None
    for inst in row['translation']:
        if inst['obligation'] == 'O-REG':
            deps = [{'kind': 'instance', 'key': key, 'domain_ref': None,
                     'primitive_id': None} for key in payload['assembly']]
            return {'id': inst['id'], 'obligation': 'O-REG',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'lifecycle_record',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': deps,
                    'contract_versions': versions}
    return None
