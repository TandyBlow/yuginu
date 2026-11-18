# -*- coding: utf-8 -*-
"""records_reg — 注册/触发/动作三类记录的内容对账。

三类记录说的是不同的事：

- **O-REG（注册）**：某个效果由哪些装配记录组成、创建点在哪、注册语句在哪。可核对：
  `assembly` 里每个记录 id 都指向本源文件里真实存在的 `O-DECL-ATTR` 记录、这些记录的
  `effect_binding` 都指向同一个创建点，`creation.call_ptr` 在该源码里确实是一次
  `Effect.CreateEffect` / `Effect.GlobalEffect` / `Clone` 调用，并且**注册语句实参变量
  在该使用点的最近绑定就是这条记录声明的创建点**（同名局部常有多处绑定，只按名字拼
  会把别处的创建点和别处的注册语句凑成一条记录，实测 `script/c11136371.lua`）。
- **O-TRIGGER（触发码）**：某条装配语句把效果码设成什么、该效果是什么类型。可核对：
  该语句在源码里是 `SetCode(<码>)`，码的文本等于记录写的常量名；同一条效果上的
  `SetType(...)` 实参里含记录声称的效果类型。
- **O-ACTION（动作原语）**：某条语句调用了哪个动作原语、实参是什么。可核对：终点名映射
  自合同登记表，实参文本与记录一致（数字按值比）。
"""
import json
import pathlib
import re

from . import (records_attr, records_content, records_repr, records_scope,
               records_trigger)

CREATE_ENDPOINTS = ('Effect.CreateEffect', 'CreateEffect',
                    'Effect.GlobalEffect', 'GlobalEffect', 'Clone')

CONTRACT_DIR = (pathlib.Path(__file__).resolve().parents[1]
                / 'closure_contract')
_ASSEMBLY_CACHE = {}


def assembly_methods():
    """冻结合同里 `kind == engine_assembly` 的方法名 → 槽位。

    只读合同（`primitive_contract.json`），不读生产实现：这样「记录漏了某条装配」
    是独立判出来的，不是照着生产的装配表自证。
    """
    if 'methods' in _ASSEMBLY_CACHE:
        return _ASSEMBLY_CACHE['methods']
    data = json.loads((CONTRACT_DIR / 'primitive_contract.json')
                      .read_text('utf-8'))
    out = {}
    for entry in data.get('engine_endpoints') or []:
        if entry.get('kind') != 'engine_assembly':
            continue
        head = (entry.get('sig') or '').split('(')[0]
        name = head.rsplit(':', 1)[-1].rsplit('.', 1)[-1]
        out[name] = entry.get('slot')
    _ASSEMBLY_CACHE['methods'] = out
    return out


STATEMENT_KINDS = ('local', 'assign', 'call_stmt', 'return', 'if', 'while',
                   'for', 'repeat', 'do', 'break', 'function_def')


def _walk_statements(node):
    """递归产出函数体里的每条语句（含嵌套块）。

    独立解析器的语句节点用 `kind` 区分（`local` / `call_stmt` / `if` / `while` …），
    表达式节点用 `kind` 的另一组值（`call` / `invoke` / `name` …）。只产出语句，
    否则同一个调用会被父语句和表达式各数一次。
    """
    if isinstance(node, list):
        for item in node:
            yield from _walk_statements(item)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') in STATEMENT_KINDS:
        yield node
    for key in ('body', 'branches', 'orelse'):
        value = node.get(key)
        if isinstance(value, (list, dict)):
            yield from _walk_statements(value)


def _invoke_of(statement):
    """语句 → 它调用的 Invoke 节点（`e:SetType(...)` 这种），没有则 None。"""
    if not isinstance(statement, dict):
        return None
    expr = statement.get('expr')
    if isinstance(expr, dict) and expr.get('kind') == 'invoke':
        return expr
    return None


def assembly_from_source(function_node, var, creation_line):
    """源码里同一绑定内的装配调用 → {方法名: [行号]}（只收合同登记的方法）。"""
    methods = assembly_methods()
    out = {}
    for statement in _walk_statements((function_node or {}).get('body')):
        call = _invoke_of(statement)
        if call is None or call.get('method') not in methods:
            continue
        obj = call.get('obj') or {}
        if obj.get('kind') != 'name' or obj.get('name') != var:
            continue
        line = statement.get('line') or call.get('line')
        if not line:
            continue
        hit = records_scope.binding(function_node, var, line)
        if hit is None or hit[0] != creation_line:
            continue
        out.setdefault(call.get('method'), []).append(line)
    return out


def _payload(record):
    return (record.get('representations') or [{}])[0].get('payload') or {}


def _call_text(node):
    return (node or {}).get('text') or ''


def _library_creation_ok(path, call_ptr, lib_ref):
    """Q-§7：卡内库调用 → 公共库内已证明创建点；独立复核。"""
    if not isinstance(lib_ref, str) or '#' not in lib_ref:
        return False, 'lib_ref_missing'
    lib_path, ptr = lib_ref.split('#', 1)
    if lib_path not in ('script/utility.lua', 'script/procedure.lua',
                        'script/constant.lua'):
        return False, 'lib_path_unknown'
    try:
        from verify_closure_context import doc_at
        from verify_closure_common import try_resolve
        from verify_closure_expect import _proven, _utility_returns
    except ImportError:
        return False, 'verifier_import_failed'
    doc = doc_at(lib_path)
    node = try_resolve(doc, ptr)
    if not isinstance(node, dict) or not _proven(doc, ptr, node, 0):
        return False, 'lib_creation_not_proven'
    call = try_resolve(doc_at(path), call_ptr)
    callee = (call or {}).get('callee') or {}
    name = (callee.get('name') or '').split('.')[-1]
    if not name:
        return False, 'card_call_unresolved'
    if _utility_returns(name) != lib_ref:
        return False, 'lib_return_mismatch'
    return True, 'ok'


def check_registration(path, record, index, records_by_id):
    payload = _payload(record)
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-REG'}
    assembly = payload.get('assembly') or []
    if not assembly:
        row['status'] = 'assembly_empty'
        return row
    missing = [key for key in assembly if key not in records_by_id]
    row['assembly_size'] = len(assembly)
    row['assembly_missing'] = missing[:5]
    if missing:
        row['status'] = 'assembly_record_missing'
        return row
    bindings = set()
    not_decl = []
    for key in assembly:
        entry = records_by_id[key]
        if entry.get('obligation') != 'O-DECL-ATTR':
            not_decl.append(key)
            continue
        bindings.add(_payload(entry).get('effect_binding'))
    row['assembly_bindings'] = len(bindings)
    row['assembly_not_decl_attr'] = not_decl[:5]
    if not_decl:
        row['status'] = 'assembly_not_decl_attr'
        return row
    if len(bindings) > 1:
        row['status'] = 'assembly_cross_effect'
        return row
    creation = (payload.get('creation') or {}).get('call_ptr')
    row['creation_call_ptr'] = creation
    if creation:
        node, reason = records_content._locate(creation, index)
        if node is None:
            row['status'] = reason or 'creation_ptr_unresolved'
            return row
        text = _call_text(node)
        row['creation_text'] = text
        creation_payload = payload.get('creation') or {}
        if creation_payload.get('origin') == 'library_return':
            ok, detail = _library_creation_ok(
                path, creation, creation_payload.get('lib_creation_ptr'))
            row['library_creation'] = detail
            if not ok:
                row['status'] = 'library_creation_unproved'
                return row
        elif not any(endpoint in text for endpoint in CREATE_ENDPOINTS):
            row['status'] = 'creation_not_effect_creation'
            return row
    registration = payload.get('registration') or {}
    reg_ptr = registration.get('call_ptr')
    row['registration_call_ptr'] = reg_ptr
    if reg_ptr and creation:
        # 注册语句里的效果变量，它的**最近绑定**必须就是这条记录声明的创建点；
        # 否则记录把别处的创建点和别处的注册语句拼在了一起（同名局部有多处绑定）。
        found = _effect_variable_binding(index, reg_ptr)
        row['registration_binding_line'] = found
        creation_line = _statement_line(index, creation)
        row['creation_line'] = creation_line
        if found is None or creation_line is None:
            row['status'] = 'registration_binding_unresolved'
            return row
        if found != creation_line:
            row['status'] = 'registration_binding_differs'
            return row
        # 装配完整性：同一绑定内、合同登记为 engine_assembly 的调用，一条都不能漏。
        function_node = (index.get('functions') or {}).get(
            _statement_key(creation)[0] if _statement_key(creation) else None)
        if function_node is None:
            parts = creation.lstrip('/').split('/')
            function_node = (index.get('functions') or {}).get(
                parts[1] if len(parts) > 1 else None)
        var = ((payload.get('runtime_context') or {}).get('owner'))
        if function_node is not None and var:
            source_assembly = assembly_from_source(function_node, var,
                                                   creation_line)
            # 装配项是记录 id（`path#/functions/...#O-DECL-ATTR`），要先取出指针
            listed = {_statement_line(index, _pointer_of(key))
                      for key in assembly}
            missing = {method: lines for method, lines in source_assembly.items()
                       if not any(line in listed for line in lines)}
            row['assembly_source_methods'] = sorted(source_assembly)
            if missing:
                row['assembly_missing_methods'] = sorted(missing)
                row['status'] = 'assembly_incomplete'
                return row
    row['status'] = 'agrees'
    return row


def _pointer_of(record_key):
    """记录 id → 指针：`path#/functions/...#O-DECL-ATTR` → `/functions/...`。"""
    parts = (record_key or '').split('#')
    if len(parts) >= 2 and parts[1].startswith('/'):
        return parts[1]
    return record_key or ''


def _statement_key(ptr):
    """指针 → (函数名, 最外层语句序号)；与 `source_obligations._statement_key` 同规则。"""
    parts = (ptr or '').lstrip('/').split('/')
    if len(parts) < 5 or parts[0] != 'functions':
        return None
    for position in range(len(parts) - 1):
        if parts[position] == 'body' and parts[position + 1] == 'body':
            try:
                return (parts[1], int(parts[position + 2]))
            except (IndexError, ValueError):
                return None
    return None


def _resolve_within(statement, ptr):
    """在外层语句节点里沿指针余下路径下钻到目标节点。"""
    parts = (ptr or '').lstrip('/').split('/')
    for position in range(len(parts) - 1):
        if parts[position] == 'body' and parts[position + 1] == 'body':
            segments = parts[position + 3:]
            break
    else:
        return None
    if not segments:
        return statement
    return records_repr.resolve_path(statement, segments)


def _statement_line(index, ptr):
    """指针指向的节点在独立 AST 里的行号（沿 pointers 的路径精确下钻）。

    嵌套语句（`.../branches/0/body/body/1/body/body/3/values/0`）不能只用外层语句的
    行号，否则「最近绑定」和「创建点」会被压到同一行，检查形同虚设。
    """
    key = _statement_key(ptr)
    if key is None:
        return None
    statement = (index.get('statements') or {}).get(key)
    if statement is None:
        return None
    parts = (ptr or '').lstrip('/').split('/')
    for position in range(len(parts) - 1):
        if parts[position] == 'body' and parts[position + 1] == 'body':
            segments = parts[position + 3:]
            break
    else:
        return None
    if not segments:
        return statement.get('line')
    node = records_repr.resolve_path(statement, segments)
    if isinstance(node, dict) and node.get('line'):
        return node.get('line')
    return None


def _effect_variable_binding(index, reg_ptr):
    """注册语句实参（效果变量）在使用点的最近绑定所在行号。

    必须**沿指针下钻**到那一条注册语句：一个外层语句（`if`/`while`）里可能有多条
    `RegisterEffect`，取第一条会拿到别的效果对象的注册点。
    """
    from . import records_scope

    key = _statement_key(reg_ptr)
    if key is None:
        return None
    statement = (index.get('statements') or {}).get(key)
    function_node = (index.get('functions') or {}).get(key[0])
    if statement is None or function_node is None:
        return None
    node = _resolve_within(statement, reg_ptr)
    if node is None:
        return None
    call = None

    def walk(node):
        nonlocal call
        if isinstance(node, dict):
            if node.get('kind') == 'invoke' and                     node.get('method') == 'RegisterEffect':
                call = node
            elif node.get('kind') == 'call' and call is None:
                callee = node.get('callee') or {}
                if callee.get('kind') == 'field' and                         callee.get('name') == 'RegisterEffect':
                    call = node
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(node)
    if call is None:
        return None
    args = call.get('args') or []
    if not args or (args[0] or {}).get('kind') != 'name':
        return None
    hit = records_scope.binding(function_node, args[0].get('name'),
                                call.get('line') or statement.get('line') or 0)
    return hit[0] if hit else None


def check_trigger(path, record, index):
    """触发码检查委托给 `records_trigger`（含跨语句 SetType 收集）。"""
    return records_trigger.check_trigger(path, record, index)


def check_action(path, record, index, names):
    payload = _payload(record)
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-ACTION',
           'ptr': ptr}
    node, reason = records_content._locate(ptr, index)
    if node is None:
        row['status'] = reason
        return row
    calls = records_content.calls_in(node)
    expected = names.get(payload.get('primitive_id'))
    row['expected_endpoint'] = expected
    row['source_endpoints'] = [call['endpoint'] for call in calls]
    if not expected:
        row['status'] = 'no_expected_endpoint'
        return row
    matching = [call for call in calls
                if records_content._bare(call['endpoint'])
                == records_content._bare(expected)]
    if not matching:
        row['status'] = 'endpoint_differs'
        return row
    call = matching[0]
    mismatched = []
    compared = 0
    for arg in payload.get('args') or []:
        slot = arg.get('slot')
        literal = arg.get('literal')
        if literal is None or not isinstance(slot, int) or \
                not 0 <= slot < len(call['args']):
            continue
        actual = call['args'][slot]
        compared += 1
        if not records_attr._same_literal(actual, literal):
            mismatched.append({'slot': slot, 'claimed': literal,
                               'source': actual})
    row['args_compared'] = compared
    row['args_mismatched'] = mismatched
    row['status'] = 'args_differ' if mismatched else 'agrees'
    return row


def summarize(rows):
    statuses = {}
    by_obligation = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
        bucket = by_obligation.setdefault(row['obligation'], {})
        bucket[row['status']] = bucket.get(row['status'], 0) + 1
    return {'records': len(rows), 'statuses': dict(sorted(statuses.items())),
            'by_obligation': {key: dict(sorted(value.items()))
                              for key, value in sorted(by_obligation.items())},
            'agrees': statuses.get('agrees', 0)}
