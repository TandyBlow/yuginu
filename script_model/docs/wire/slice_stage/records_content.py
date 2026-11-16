# -*- coding: utf-8 -*-
"""records_content — 记录内容对账（用合同登记名 + 源码独立解析，两者都比）。

和 `records_stage` 的区别：那边只查「指针落得到、构造对得上」，这边查**记录说的内容
在源码里是不是那样**：

1. **终点一致**：记录的 `target.primitive_id` 在合同里对应哪个被调名，源码该语句
   实际调用的被调名是否就是它；
2. **实参一致**：记录 payload 里 `args[].literal` 给出的常量名/名字，与该实参在源码
   里的**逐字文本**是否相同（这是「动态值保留完整表达式」在记录层的体现）；
3. **域一致**：`target.domain_id` 型依赖对应库函数域，源码该语句的被调名是否指向它。

判据来源：合同登记表（`primitive_contract.json`，只读）+ 源码独立解析。不读生产
别的产物，也不从生产的答案反推期望值。
"""
import json
import pathlib

from second_impl import lua_parse_stmt, slice_effects_ast as ast_mod

from . import records_attr, records_repr, records_scope

CONTRACT = pathlib.Path(__file__).resolve().parents[1] / 'closure_contract'


def primitive_names():
    """合同条目 id → 被调名（方法名 / 字段调用名 / 库函数域名）。"""
    data = json.loads((CONTRACT / 'primitive_contract.json').read_text('utf-8'))
    mapping = {}
    for entry in data.get('engine_endpoints') or []:
        head = (entry.get('sig') or '').split('(')[0].strip()
        name = head.split(':')[-1] if ':' in head else head
        mapping[entry.get('id')] = name
    for entry in data.get('lib_domain_functions') or []:
        mapping[entry.get('id')] = entry.get('domain')
    for entry in data.get('lua_std_primitives') or []:
        head = (entry.get('sig') or '').split('(')[0].strip()
        mapping[entry.get('id')] = head
    for entry in data.get('lib_refs_non_domain') or []:
        head = (entry.get('sig') or '').split('(')[0].strip()
        mapping[entry.get('id')] = head
    return mapping


def _call_endpoint(call):
    if call.get('kind') == 'invoke':
        return call.get('method') or ''
    callee = call.get('callee') or {}
    if callee.get('kind') == 'field':
        return f'{_text(callee.get("obj"))}.{callee.get("name")}'
    if callee.get('kind') == 'name':
        return callee.get('name') or ''
    return ''


def _text(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    return node.get('text') or ''


def script_index(src):
    """→ {'functions': {名: 函数节点}, 'top': 顶层语句列表}。

    记录指针会落在嵌套函数字面量里（`values/0/body/body/N`），所以这里不按
    「(函数名, 语句序号)」建索引，而是保留整棵树按指针定位。
    """
    functions = {}
    top = []
    for stmt in lua_parse_stmt.parse(src):
        if stmt.get('kind') in ('function_def', 'local_function'):
            name = stmt.get('name')
            if name:
                functions[name] = stmt
            continue
        if stmt.get('kind') == 'assign':
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                target = (stmt.get('targets') or [{}])[0]
                name = target.get('name') if target.get('kind') == 'name'                     else (target.get('text') or '')
                if name:
                    functions[name] = values[0]
                continue
        top.append(stmt)
    return {'functions': functions, 'top': top}


def calls_in(node):
    """收集节点子树里的全部调用（终点名 + 实参文本 + 行号）。"""
    calls = []
    ast_mod._calls(node, calls)
    rows = []
    for call in calls:
        rows.append({'endpoint': _call_endpoint(call),
                     'args': [_text(a) for a in call.get('args') or []],
                     'line': call.get('line') or 0})
    return rows


RECEIVERS = ('Card.', 'Duel.', 'Effect.', 'Auxiliary.', 'aux.', 'Group.')


def _bare(name):
    """终点名归一：只把 `aux.` 视作 `Auxiliary.` 的别名，其余接收者保留。

    之前这里把所有接收者前缀都剥掉，于是 `Card.X` 与 `Duel.X` 会被当成同一个终点——
    那是把「同名不同接收者」当成一致，不能作为证明。
    """
    if name.startswith('aux.'):
        return 'Auxiliary.' + name[4:]
    return name


def _split(name):
    for prefix in RECEIVERS:
        if name.startswith(prefix):
            return prefix[:-1], name[len(prefix):]
    return None, name


def _payload(record):
    for rep in record.get('representations') or []:
        if rep.get('payload'):
            return rep['payload']
    return {}


def _locate(ptr, index):
    """按记录指针定位到节点（函数体路径或顶层路径）；定位不到返回 (None, 原因)。"""
    parts = (ptr or '').lstrip('/').split('/')
    if not parts or not parts[0]:
        return None, 'not_statement_scoped'
    if parts[0] == 'functions' and len(parts) >= 2:
        node = index['functions'].get(parts[1])
        if node is None:
            return None, 'function_missing_in_independent'
        if len(parts) == 2:
            return node, None
        if len(parts) >= 5 and parts[2] == 'body' and parts[3] == 'body':
            try:
                first = int(parts[4])
            except ValueError:
                return None, 'not_statement_scoped'
            body = node.get('body') or []
            if first >= len(body):
                return None, 'statement_missing_in_independent'
            resolved = records_repr.resolve_path(body[first], parts[5:])
            if resolved is None:
                return None, 'path_not_comparable'
            return resolved, None
        return None, 'not_statement_scoped'
    if parts[0] == 'top_body' and len(parts) >= 3 and parts[1] == 'body':
        try:
            first = int(parts[2])
        except ValueError:
            return None, 'not_statement_scoped'
        top = index['top']
        if first >= len(top):
            return None, 'statement_missing_in_independent'
        resolved = records_repr.resolve_path(top[first], parts[3:])
        if resolved is None:
            return None, 'path_not_comparable'
        return resolved, None
    return None, 'not_statement_scoped'


def check_record(path, record, index, names):
    """→ 内容对账结果：终点是否一致、实参是否一致。"""
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    node, reason = _locate(ptr, index)
    row = {'path': path, 'id': record.get('id'),
           'obligation': record.get('obligation'), 'ptr': ptr}
    if node is None:
        row['status'] = reason
        return row
    entries = calls_in(node)
    payload = _payload(record)
    target = payload.get('target') or {}
    expected = names.get(target.get('primitive_id')) or target.get('domain_id')
    if not expected:
        row['status'] = 'no_expected_endpoint'
        return row
    endpoints = [entry['endpoint'] for entry in entries]
    row['expected_endpoint'] = expected
    row['source_endpoints'] = endpoints
    expected_receiver, expected_name = _split(_bare(expected))
    matches = []
    receiver_differs = []
    for entry in entries:
        receiver, name = _split(_bare(entry['endpoint']))
        if name != expected_name:
            continue
        if expected_receiver is None or receiver is None:
            matches.append(entry)
        elif receiver == expected_receiver:
            matches.append(entry)
        else:
            receiver_differs.append(entry)
    row['endpoint_matches'] = bool(matches)
    if not matches:
        if receiver_differs:
            rows = ', '.join(entry['endpoint'] for entry in receiver_differs)
            row['status'] = 'endpoint_receiver_differs'
            row['candidates'] = [entry['line'] for entry in receiver_differs]
            row['note'] = f'same method on a different receiver: {rows}'
            return row
        row['status'] = 'endpoint_differs'
        return row
    if len(matches) > 1:
        row['status'] = 'ambiguous_call'
        row['candidates'] = [entry['line'] for entry in matches]
        return row
    call = matches[0]
    # 接收者是名字时，检查它在该行没有被局部/参数遮蔽（遮蔽后不是引擎/库对象）
    receiver = _split(_bare(call['endpoint']))[0]
    if receiver is not None:
        parts = ptr.lstrip('/').split('/')
        function_node = index.get('functions', {}).get(parts[1])             if len(parts) > 1 else None
        shadowed = None if function_node is None else             records_scope.shadowed(function_node, receiver, call['line'])
        row['receiver_shadowed'] = shadowed
        if shadowed:
            row['status'] = 'endpoint_receiver_shadowed'
            return row
    mismatched = []
    compared = 0
    skipped = 0
    for arg in payload.get('args') or []:
        literal = arg.get('literal')
        slot = arg.get('slot')
        if literal is None and arg.get('value_kind') == 'expr'                 and isinstance(slot, int):
            # 记录声称「第 slot 个实参是这个表达式，指针在这儿」：两件都能查
            arg_ptr = arg.get('ptr') or ''
            node2, _why = _locate(arg_ptr, index)
            if node2 is None:
                mismatched.append({'slot': slot, 'claimed': 'expr',
                                   'source': None,
                                   'reason': 'arg_ptr_unresolved'})
                continue
            if not 0 <= slot < len(call['args']):
                mismatched.append({'slot': slot, 'claimed': _text(node2),
                                   'source': None,
                                   'reason': 'slot_out_of_range'})
                continue
            compared += 1
            if _text(node2) != call['args'][slot]:
                mismatched.append({'slot': slot, 'claimed': _text(node2),
                                   'source': call['args'][slot],
                                   'reason': 'expr_text_differs'})
            continue
        if (literal is None and arg.get('value_kind') == 'lit'
                and isinstance(slot, int)):
            # `literal: null` 就是源码里的 nil：能比
            if not 0 <= slot < len(call['args']):
                mismatched.append({'slot': slot, 'claimed': None,
                                   'source': None,
                                   'reason': 'slot_out_of_range'})
                continue
            compared += 1
            if call['args'][slot] != 'nil':
                mismatched.append({'slot': slot, 'claimed': None,
                                   'source': call['args'][slot],
                                   'reason': 'claimed_nil_differs'})
            continue
        if literal is None or not isinstance(slot, int):
            skipped += 1
            continue
        if not 0 <= slot < len(call['args']):
            mismatched.append({'slot': slot, 'claimed': literal,
                               'source': None, 'reason': 'slot_out_of_range'})
            continue
        actual = call['args'][slot]
        compared += 1
        if not records_attr._same_literal(actual, literal):
            mismatched.append({'slot': slot, 'claimed': literal,
                               'source': actual})
    row['args_compared'] = compared
    row['args_skipped'] = skipped
    row['args_mismatched'] = mismatched
    if mismatched:
        row['status'] = 'args_differ'
        return row
    row['source_arg_count'] = len(call['args'])
    row['args_declared'] = len(payload.get('args') or [])
    if compared == 0:
        if row['args_declared'] == 0 and row['source_arg_count'] == 0:
            # 记录与源码都没有实参：声明的全部内容（终点+接收者+零实参）都核过了
            row['status'] = 'agrees'
            return row
        if row['args_declared'] == 0:
            # 记录对源码里真实存在的实参一字未提：这是覆盖缺口，不是一致
            row['status'] = 'args_undeclared'
            return row
        # 记录声明了实参但没有一个能比：终点一致只证明「这条语句调了这个方法」
        row['status'] = 'endpoint_only'
        return row
    row['status'] = 'agrees'
    return row


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    agreement_rows = [row for row in rows
                      if row['status'] in ('agrees', 'args_differ')]
    return {'records': len(rows), 'statuses': dict(sorted(statuses.items())),
            'agrees': statuses.get('agrees', 0),
            'args_checked': sum(1 for row in agreement_rows
                                if (row.get('args_compared') or 0) > 0),
            'args_compared': sum(row.get('args_compared') or 0
                                 for row in agreement_rows)}
