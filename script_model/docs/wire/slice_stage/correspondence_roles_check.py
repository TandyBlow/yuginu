# -*- coding: utf-8 -*-
"""correspondence_roles_check — O-CONDITION/TARGET/OPERATION/COST 逐记录判据。

两类载荷：
- `handler_function`：实参是函数引用；同名顶层函数可核 definition（名字/路径/摘要）与 params；
- `value_expression`：实参是值；核 expr_kind、名字、parent_struct 指回本行 O-REPR-STRUCT。
公共库函数按库源声明判（表声明 + 别名 + 函数签名）；其余外部/本地/内联与字面量如实未判。
"""
import hashlib

METHODS = {'SetCondition', 'SetTarget', 'SetOperation', 'SetCost', 'SetValue'}
LIB_PATHS = ('script/utility.lua', 'script/procedure.lua', 'script/constant.lua')


def library_index(archive):
    """公共库源侧事实：表声明→路径、别名、顶层函数形参。"""
    from second_impl import lua_parse_stmt
    tables, aliases, files = {}, {}, {}
    for path in LIB_PATHS:
        try:
            raw = archive.read(path)
        except KeyError:
            continue
        body = lua_parse_stmt.parse(raw.decode('utf-8', errors='replace'))
        functions = {stmt.get('name'): stmt.get('params') for stmt in body
                     if stmt.get('kind') in ('function_def', 'local_function')}
        for stmt in body:
            if stmt.get('kind') != 'assign':
                continue
            targets = stmt.get('targets') or []
            values = stmt.get('values') or []
            for target, value in zip(targets, values):
                if target.get('kind') != 'name':
                    continue
                if value.get('kind') == 'name':
                    aliases.setdefault(target['name'], value['name'])
                elif value.get('kind') == 'table':
                    tables.setdefault(target['name'], path)
        files[path] = {'sha': hashlib.sha256(raw).hexdigest(),
                       'functions': functions}
    return {'tables': tables, 'aliases': aliases, 'files': files}


def _library_handler(text, payload, libraries, totals):
    parts = text.split('.')
    if len(parts) != 2 or not all(part.isidentifier() for part in parts):
        return None
    resolved = libraries['aliases'].get(parts[0], parts[0])
    path = libraries['tables'].get(resolved)
    if path is None or path not in libraries['files']:
        return None
    expected = f'{resolved}.{parts[1]}'
    definition = payload.get('definition') or {}
    if definition.get('function') != expected:
        totals['C13_definition_name'] += 1
        return 'failed'
    if definition.get('path') != path:
        totals['C13_definition_path'] += 1
        return 'failed'
    library = libraries['files'][path]
    if definition.get('script_sha256') != library['sha']:
        totals['C13_definition_sha'] += 1
        return 'failed'
    params = library['functions'].get(expected)
    if params is None:
        totals['handler_library_absent'] += 1
        return 'unjudged'
    if payload.get('params') != params:
        totals['C13_params'] += 1
        return 'failed'
    totals['handler_library'] += 1
    return 'proven'


def _parent(call, payload, struct_key, totals):
    parent = payload.get('parent_struct')
    if not isinstance(parent, dict):
        totals['C13_parent_missing'] += 1
        return False
    if parent.get('slot_ptr') != call['ptr'] + '/args/0':
        totals['C13_parent_slot_mismatch'] += 1
        return False
    if struct_key is not None and parent.get('key') != struct_key:
        totals['C13_parent_key_mismatch'] += 1
        return False
    return True


def _handler(call, payload, functions, path, sha, totals, libraries=None):
    text = call['args_texts'][0] if call.get('args_texts') else ''
    definition = payload.get('definition') or {}
    if text not in functions:
        if libraries is not None:
            state = _library_handler(text, payload, libraries, totals)
            if state is not None:
                return state
        totals['handler_external'] += 1
        return 'unjudged'
    totals['handler_same_script'] += 1
    if definition.get('function') != text:
        totals['C13_definition_name'] += 1
        return 'failed'
    if definition.get('path') != path:
        totals['C13_definition_path'] += 1
        return 'failed'
    if definition.get('script_sha256') != sha:
        totals['C13_definition_sha'] += 1
        return 'failed'
    if payload.get('params') != functions[text]:
        totals['C13_params'] += 1
        return 'failed'
    totals['handler_proven'] += 1
    return 'proven'


def _value(call, payload, struct_key, totals):
    if not call.get('args'):
        totals['C13_no_source_arg'] += 1
        return 'unjudged'
    source = call['args'][0]
    if source['value_kind'] is None:
        totals['C13_arg_unjudged'] += 1
        return 'unjudged'
    if source['value_kind'] == 'lit':
        totals['C13_literal_unjudged'] += 1
        return 'unjudged'
    if payload.get('expr_kind') != source['value_kind']:
        totals['C13_expr_kind'] += 1
        return 'failed'
    if source['value_kind'] == 'const_ref':
        if payload.get('const_ref') != source['literal']:
            totals['C13_const_ref'] += 1
            return 'failed'
    if source['value_kind'] == 'name' and payload.get('name') != source['literal']:
        totals['C13_name'] += 1
        return 'failed'
    if not _parent(call, payload, struct_key, totals):
        return 'failed'
    totals['value_proven'] += 1
    return 'proven'


def check_record(record, row, call, functions, path, sha, totals,
                 libraries=None):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') not in (
            'handler_function', 'value_expression'):
        totals['C13_representation'] += 1
        return
    if (record.get('evidence') or {}).get('source_sha256') != sha:
        totals['C13_sha_mismatch'] += 1
        return
    if call.get('method') not in METHODS:
        totals['C13_method_out'] += 1
        return
    kind = reps[0]['kind']
    payload = reps[0].get('payload') or {}
    struct_key = None
    entries = [item for item in row.get('translation') or []
               if item.get('obligation') == 'O-REPR-STRUCT']
    if len(entries) == 1:
        struct_key = entries[0].get('id')
    if kind == 'handler_function':
        state = _handler(call, payload, functions, path, sha, totals,
                         libraries)
    else:
        state = _value(call, payload, struct_key, totals)
    totals['content_' + state] += 1
