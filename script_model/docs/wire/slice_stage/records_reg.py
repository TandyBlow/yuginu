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


LIBS = ('script/utility.lua', 'script/procedure.lua', 'script/constant.lua')


def _split_ptr(ptr):
    """`<lib path>#<ptr>` → (lib_path, ptr)；裸指针 → (None, ptr)。"""
    if isinstance(ptr, str) and '#' in ptr:
        head, tail = ptr.split('#', 1)
        if head in LIBS and tail.startswith('/functions/'):
            return head, tail
    return None, ptr


def _lib_call_value(doc, use_ptr, value, depth=0):
    """库调用的右值：直接 `aux.X(...)` 或 `e1:Clone()` 的源是库调用。"""
    if depth > 4 or not isinstance(value, dict):
        return None
    if value.get('node') == 'Invoke' and value.get('method') == 'Clone':
        obj = value.get('obj') or {}
        if obj.get('node') != 'Name':
            return None
        return _lib_call_value(doc, use_ptr, _assigned(doc, use_ptr,
                                                      obj.get('id')),
                               depth + 1)
    callee = value.get('callee') or {}
    obj = callee.get('obj') or {}
    name = (callee.get('name') or '').split('.')[-1]
    if value.get('node') == 'Call' and name == 'Clone' \
            and obj.get('node') == 'Name' and obj.get('id') == 'Effect':
        args = value.get('args') or []
        if not args or args[0].get('node') != 'Name':
            return None
        return _lib_call_value(doc, use_ptr, _assigned(doc, use_ptr,
                                                      args[0].get('id')),
                               depth + 1)
    return value if name else None


def _assigned(doc, use_ptr, var):
    from verify_closure_expect import assignment_at
    hit = assignment_at(doc, use_ptr, var)
    return hit[1] if hit else None


def _library_creation_ok(path, call_ptr, lib_ref):
    """Q-§7：卡内库调用 → 公共库内已证明创建点；独立复核。

    `e2=e1:Clone()` 且 e1 来自库时，Clone 的源也按同一规则复核（Q-§7 D）。
    """
    if not isinstance(lib_ref, str) or '#' not in lib_ref:
        return False, 'lib_ref_missing'
    lib_path, ptr = lib_ref.split('#', 1)
    if lib_path not in LIBS:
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
    if not isinstance(call, dict):
        return False, 'card_call_unresolved'
    value = _lib_call_value(doc_at(path), call_ptr, call)
    if value is None:
        return False, 'card_call_unresolved'
    callee = value.get('callee') or {}
    name = (callee.get('name') or '').split('.')[-1]
    obj = callee.get('object') or callee.get('obj') or {}
    if not name or (obj and obj.get('id') not in ('aux', 'Auxiliary')):
        return False, 'card_call_unresolved'
    if _utility_returns(name) != lib_ref:
        return False, 'lib_return_mismatch'
    return True, 'ok'


def _lib_creation_context(lib_ref, owner):
    """库创建点 → (lib_path, fn, creation_stmt, var)。"""
    if not isinstance(lib_ref, str) or '#' not in lib_ref:
        return None
    lib_path, ptr = lib_ref.split('#', 1)
    if lib_path not in LIBS or not ptr.startswith('/functions/') \
            or not ptr.endswith('/values/0'):
        return None
    return lib_path, ptr.split('/')[2], ptr[:-len('/values/0')], owner


def _lib_invoke_ok(lib_path, ptr, var, creation_stmt, register=False):
    """库语句：同一绑定；装配方法接收者/注册实参必须是库内变量。"""
    try:
        from verify_closure_context import doc_at
        from verify_closure_common import try_resolve
        from verify_closure_expect import assignment_at
    except ImportError:
        return False, 'verifier_import_failed'
    doc = doc_at(lib_path)
    node = try_resolve(doc, ptr)
    if not isinstance(node, dict) or node.get('node') != 'Invoke':
        return False, 'lib_statement_unresolved'
    if register:
        if node.get('method') != 'RegisterEffect':
            return False, 'lib_registration_not_register'
        args = node.get('args') or []
        if not args or args[0].get('node') != 'Name' \
                or args[0].get('id') != var:
            return False, 'lib_registration_arg_differs'
    else:
        if not node.get('method'):
            return False, 'lib_assembly_method_unknown'
        obj = node.get('obj') or {}
        if obj.get('node') != 'Name' or obj.get('id') != var:
            return False, 'lib_assembly_receiver_differs'
    hit = assignment_at(doc, ptr, var)
    if hit is None or hit[0] != creation_stmt:
        return False, 'lib_binding_differs'
    return True, 'ok'


def _lib_assembly_from_source(lib_path, fn, var, creation_stmt):
    """库函数内同一绑定的 engine_assembly 方法 → {方法: [指针]}。"""
    try:
        from verify_closure_context import doc_at
        from verify_closure_expect import assignment_at, walk_stmts
    except ImportError:
        return {}
    methods = assembly_methods()
    fndef = (doc_at(lib_path) or {}).get('functions', {}).get(fn)
    if fndef is None:
        return {}
    out = {}
    for stmt, ptr in walk_stmts(fndef.get('body', {}).get('body', []),
                                f'/functions/{fn}/body/body'):
        expr = stmt.get('expr') if stmt.get('node') == 'CallStep' else None
        if not isinstance(expr, dict) or expr.get('node') != 'Invoke':
            continue
        method = expr.get('method')
        if method not in methods:
            continue
        obj = expr.get('obj') or {}
        if obj.get('node') != 'Name' or obj.get('id') != var:
            continue
        hit = assignment_at(doc_at(lib_path), ptr, var)
        if hit is None or hit[0] != creation_stmt:
            continue
        out.setdefault(method, []).append(f'{ptr}/expr')
    return out


def _lib_registration_present(lib_path, fn, var, creation_stmt):
    try:
        from verify_closure_context import doc_at
        from verify_closure_expect import assignment_at, walk_stmts
    except ImportError:
        return False
    fndef = (doc_at(lib_path) or {}).get('functions', {}).get(fn)
    if fndef is None:
        return False
    for stmt, ptr in walk_stmts(fndef.get('body', {}).get('body', []),
                                f'/functions/{fn}/body/body'):
        expr = stmt.get('expr') if stmt.get('node') == 'CallStep' else None
        if not isinstance(expr, dict) or expr.get('node') != 'Invoke' \
                or expr.get('method') != 'RegisterEffect':
            continue
        args = expr.get('args') or []
        if not args or args[0].get('node') != 'Name' \
                or args[0].get('id') != var:
            continue
        hit = assignment_at(doc_at(lib_path), ptr, var)
        if hit is not None and hit[0] == creation_stmt:
            return True
    return False


def _card_registration_present(index, fn, owner, creation_line):
    """卡内同一绑定是否有注册语句（独立 AST；invoke 与 field call 都算）。"""
    from . import records_scope
    fn_node = (index.get('functions') or {}).get(fn)
    if fn_node is None or not owner or creation_line is None:
        return False
    for statement in _walk_statements(fn_node.get('body')):
        expr = statement.get('expr') or {}
        if expr.get('kind') == 'invoke':
            if expr.get('method') != 'RegisterEffect':
                continue
        elif expr.get('kind') == 'call':
            callee = expr.get('callee') or {}
            if callee.get('kind') != 'field' \
                    or callee.get('name') != 'RegisterEffect':
                continue
        else:
            continue
        args = expr.get('args') or []
        if not args or args[0].get('kind') != 'name' \
                or args[0].get('name') != owner:
            continue
        hit = records_scope.binding(fn_node, owner,
                                    expr.get('line')
                                    or statement.get('line') or 0)
        if hit and hit[0] == creation_line:
            return True
    return False


def _grant_refs_ok(path, creation, owner, refs, index):
    if not refs:
        return True, 'ok'
    from . import records_scope
    creation_line = _statement_line(index, creation)
    for ref in refs:
        key = _statement_key(ref)
        if key is None:
            return False, 'grant_ref_unresolved'
        statement = (index.get('statements') or {}).get(key)
        fnode = (index.get('functions') or {}).get(key[0])
        if statement is None or fnode is None:
            return False, 'grant_ref_unresolved'
        node = _resolve_within(statement, ref)
        if not isinstance(node, dict):
            return False, 'grant_ref_unresolved'
        if node.get('kind') == 'invoke':
            if node.get('method') != 'SetLabelObject':
                return False, 'grant_ref_unresolved'
        elif node.get('kind') == 'call':
            callee = node.get('callee') or {}
            if callee.get('kind') != 'field' \
                    or callee.get('name') != 'SetLabelObject':
                return False, 'grant_ref_unresolved'
        else:
            return False, 'grant_ref_unresolved'
        args = node.get('args') or []
        if not args or args[0].get('kind') != 'name' \
                or args[0].get('name') != owner:
            return False, 'grant_ref_arg_differs'
        hit = records_scope.binding(fnode, owner,
                                    node.get('line')
                                    or statement.get('line') or 0)
        if hit is None or hit[0] != creation_line:
            return False, 'grant_ref_binding_differs'
    return True, 'ok'


def check_registration(path, record, index, records_by_id):
    payload = _payload(record)
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-REG'}
    assembly = payload.get('assembly') or []
    creation_payload = payload.get('creation') or {}
    creation = creation_payload.get('call_ptr')
    origin = creation_payload.get('origin')
    lib_ref = creation_payload.get('lib_creation_ptr')
    ctx = payload.get('runtime_context') or {}
    owner = ctx.get('owner')
    lib_owner = ctx.get('lib_owner')
    grant_refs = ctx.get('grant_refs') or []
    card_keys, lib_keys = [], []
    for key in assembly:
        head = key.split('#', 1)[0]
        if head in LIBS and head != path:
            lib_keys.append(key)
        else:
            card_keys.append(key)
    row['assembly_size'] = len(assembly)
    row['assembly_library'] = len(lib_keys)

    # 卡内装配：记录存在、都是 O-DECL-ATTR、指向同一效果绑定。
    if card_keys:
        missing = [key for key in card_keys if key not in records_by_id]
        row['assembly_missing'] = missing[:5]
        if missing:
            row['status'] = 'assembly_record_missing'
            return row
        bindings, not_decl = set(), []
        for key in card_keys:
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

    # 库内装配：语句在库函数里，接收者是库内变量，绑定是库创建点。
    lib_ctx = _lib_creation_context(lib_ref, lib_owner)
    if lib_keys:
        if lib_ctx is None or not lib_owner:
            row['status'] = 'library_assembly_unresolved'
            return row
        lib_path, lib_fn, lib_stmt, lib_var = lib_ctx
        for key in lib_keys:
            head, ptr = key.split('#', 1)[0], key.split('#')[1] \
                if '#' in key else ''
            if head != lib_path:
                row['status'] = 'library_assembly_path_mismatch'
                return row
            ok, detail = _lib_invoke_ok(head, ptr, lib_var, lib_stmt)
            row['library_assembly'] = detail
            if not ok:
                row['status'] = 'library_assembly_unproved'
                return row
        listed = {key.split('#')[1] for key in lib_keys}
        source = _lib_assembly_from_source(lib_path, lib_fn, lib_var,
                                           lib_stmt)
        row['library_assembly_source_methods'] = sorted(source)
        missing_methods = {
            method: ptrs for method, ptrs in source.items()
            if not any(ptr in listed for ptr in ptrs)}
        if missing_methods:
            row['library_assembly_missing_methods'] = sorted(missing_methods)
            row['status'] = 'library_assembly_incomplete'
            return row

    # 创建点：卡内创建 / 库返回（含 Clone 自库返回）。
    row['creation_call_ptr'] = creation
    creation_line = None
    if creation:
        node, reason = records_content._locate(creation, index)
        if node is None:
            row['status'] = reason or 'creation_ptr_unresolved'
            return row
        text = _call_text(node)
        row['creation_text'] = text
        if origin == 'library_return':
            ok, detail = _library_creation_ok(path, creation, lib_ref)
            row['library_creation'] = detail
            if not ok:
                row['status'] = 'library_creation_unproved'
                return row
        elif not any(endpoint in text for endpoint in CREATE_ENDPOINTS):
            row['status'] = 'creation_not_effect_creation'
            return row
        creation_line = _statement_line(index, creation)

    # 卡内注册：最近绑定必须就是这条记录声明的创建点。
    registration = payload.get('registration')
    reg_path, reg_ptr = _split_ptr((registration or {}).get('call_ptr'))
    row['registration_call_ptr'] = (registration or {}).get('call_ptr')
    if reg_ptr and registration:
        if reg_path:
            if lib_ctx is None or not lib_owner:
                row['status'] = 'library_registration_unresolved'
                return row
            lib_path, lib_fn, lib_stmt, lib_var = lib_ctx
            if reg_path != lib_path:
                row['status'] = 'library_registration_path_mismatch'
                return row
            ok, detail = _lib_invoke_ok(reg_path, reg_ptr, lib_var, lib_stmt,
                                        register=True)
            row['library_registration'] = detail
            if not ok:
                row['status'] = 'library_registration_unproved'
                return row
        elif creation:
            found = _effect_variable_binding(index, reg_ptr)
            row['registration_binding_line'] = found
            row['creation_line'] = creation_line
            if found is None or creation_line is None:
                row['status'] = 'registration_binding_unresolved'
                return row
            if found != creation_line:
                row['status'] = 'registration_binding_differs'
                return row
    elif creation:
        # 无注册：必须证明同一绑定里确实没有 RegisterEffect（模板效果/死分支）。
        if lib_ctx is not None and lib_owner:
            present = _lib_registration_present(
                lib_ctx[0], lib_ctx[1], lib_owner, lib_ctx[2])
        else:
            fn = _statement_key(creation)[0] if _statement_key(creation) \
                else None
            present = _card_registration_present(index, fn, owner,
                                                 creation_line)
        if present:
            row['status'] = 'registration_missing_in_record'
            return row

    # 装配完整性（卡内）：同一绑定内合同登记的方法一条都不能漏。
    if creation and creation_line is not None:
        function_node = (index.get('functions') or {}).get(
            _statement_key(creation)[0] if _statement_key(creation) else None)
        if function_node is None:
            parts = creation.lstrip('/').split('/')
            function_node = (index.get('functions') or {}).get(
                parts[1] if len(parts) > 1 else None)
        if function_node is not None and owner:
            source_assembly = assembly_from_source(function_node, owner,
                                                   creation_line)
            listed = {_statement_line(index, _pointer_of(key))
                      for key in card_keys}
            missing = {method: lines for method, lines in source_assembly.items()
                       if not any(line in listed for line in lines)}
            row['assembly_source_methods'] = sorted(source_assembly)
            if missing:
                row['assembly_missing_methods'] = sorted(missing)
                row['status'] = 'assembly_incomplete'
                return row

    ok, detail = _grant_refs_ok(path, creation, owner, grant_refs, index)
    if not ok:
        row['grant_refs'] = detail
        row['status'] = detail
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
