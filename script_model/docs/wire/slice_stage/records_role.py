# -*- coding: utf-8 -*-
"""records_role — 角色绑定记录的内容对账（条件/代价/目标/处理/限制/持续）。

这几种记录说的都是「这个效果把哪个函数挂在哪个角色上」：

| 义务 | 记录字段 | 源码里应看到 |
| --- | --- | --- |
| `O-CONDITION` | `definition.function/path/params` | `eN:SetCondition(<函数>)` |
| `O-COST` | 同上 | `eN:SetCost(<函数>)` |
| `O-TARGET` | 同上 | `eN:SetTarget(<函数>)` |
| `O-OPERATION` | 同上 | `eN:SetOperation(<函数>)` |
| `O-LIMIT` | `count` + `code_expr.ptr` | `eN:SetCountLimit(<count>, <表达式>)` |
| `O-DURATION` | `count` + `mask_members` | `eN:SetReset(RESET_...)` |

核对四件事，全部来自**源码独立解析 + 记录字段**：
1. 指针所在的语句确实调用了该角色对应的方法；
2. 实参文本与记录的 `definition.function` 一致（`aux.` 与 `Auxiliary.` 视为同一函数）；
3. 记录的 `definition.path` 里确有该函数，且参数表与记录一致；
4. 记录的 `definition.script_sha256` 与那份源码的实际 sha256 一致。
"""
import hashlib

from second_impl import lua_parse_stmt

from . import records_attr, records_content, records_repr

# 角色 → 允许的装配方法集合。`SetValue` 与 `SetOperation` 同为「处理」角色：
# 免疫/替代类效果的处理器就是用 `SetValue` 挂上去的（源码可见），因此两者都接受；
# 出现集合外的方法记 `role_method_unexpected`，不当作通过。
ROLE_METHODS = {'O-CONDITION': ('SetCondition',),
                'O-COST': ('SetCost',),
                'O-TARGET': ('SetTarget',),
                'O-OPERATION': ('SetOperation', 'SetValue'),
                'O-LIMIT': ('SetCountLimit',),
                'O-DURATION': ('SetReset',)}


def _normalize(name):
    if not name:
        return name
    if name.startswith('aux.'):
        return 'Auxiliary.' + name[4:]
    if name.startswith('Auxiliary.'):
        return name
    return name


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _functions_in(src, cache=None, key=None):
    """→ {函数名: (参数名列表, 是否有 ...)}；同一个源码只解析一次。"""
    if cache is not None and key in cache:
        return cache[key]
    out = {}
    for node in lua_parse_stmt.parse(src):
        if node.get('kind') in ('function_def', 'local_function'):
            name = node.get('name')
        elif node.get('kind') == 'assign':
            values = node.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                target = (node.get('targets') or [{}])[0]
                name = target.get('name') if target.get('kind') == 'name' \
                    else (target.get('text') or '')
                node = values[0]
            else:
                continue
        else:
            continue
        if not name:
            continue
        params = []
        vararg = bool(node.get('vararg'))
        for param in node.get('params') or []:
            if isinstance(param, dict):
                params.append(param.get('name'))
            elif param == '...':
                vararg = True
            else:
                params.append(param)
        out[name] = (params, vararg)
    if cache is not None:
        cache[key] = out
    return out


def _local_binding(function_node, name):
    """在本函数里找 `local <name> = <表达式>`，返回该表达式的文本。"""
    found = []

    def walk(node):
        if found or not isinstance(node, dict):
            return
        if node.get('kind') == 'local':
            names = node.get('names') or []
            if names == [name] and node.get('values'):
                value = node['values'][0]
                found.append(value.get('text') or '')
                return
        if node.get('kind') == 'assign':
            targets = node.get('targets') or []
            values = node.get('values') or []
            if len(targets) == 1 and len(values) == 1 and                     targets[0].get('kind') == 'name' and                     targets[0].get('name') == name:
                found.append(values[0].get('text') or '')
                return
        for value in node.values():
            if isinstance(value, dict):
                walk(value)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

    walk(function_node)
    return found[0] if found else None


def check_definition(record, node, sources, funcs_cache=None):
    """定义是否存在、参数是否一致、源码 sha 是否一致 → (问题列表, 细节)。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    definition = payload.get('definition') or {}
    name = definition.get('function')
    path = definition.get('path')
    problems = []
    detail = {'function': name, 'path': path}
    if not name or not path:
        return ['definition_missing_fields'], detail
    src = sources(path)
    if src is None:
        return ['definition_path_unreadable'], detail
    if definition.get('script_sha256') and \
            definition['script_sha256'] != _sha(src):
        problems.append('script_sha256_differs')
    funcs = _functions_in(src, funcs_cache, path)
    if name not in funcs:
        problems.append('function_missing_in_path')
        return problems, detail
    params, vararg = funcs[name]
    claimed = payload.get('params')
    detail['params'] = params
    detail['vararg'] = vararg
    if claimed is not None:
        if list(claimed)[:len(params)] != params:
            problems.append('params_differ')
        elif vararg and '...' not in list(claimed):
            problems.append('vararg_marker_missing')
    return problems, detail


def check_role(path, record, index, sources, funcs_cache=None):
    obligation = record.get('obligation')
    methods = ROLE_METHODS.get(obligation, ())
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    row = {'path': path, 'id': record.get('id'), 'obligation': obligation,
           'ptr': ptr}
    node, reason = records_content._locate(ptr, index)
    if node is None:
        row['status'] = reason
        return row
    calls = records_content.calls_in(node)
    matching = [call for call in calls
                if any(call['endpoint'].endswith(method) for method in methods)]
    row['source_endpoints'] = [call['endpoint'] for call in calls]
    row['role_methods_expected'] = list(methods)
    if not matching:
        row['status'] = 'role_call_missing'
        return row
    row['role_method'] = matching[0]['endpoint']
    if obligation in ('O-LIMIT', 'O-DURATION'):
        return _check_limit(row, record, payload, matching[0])
    call = matching[0]
    row['source_argument'] = call['args'][0] if call['args'] else None
    definition = payload.get('definition') or {}
    if not definition:
        # 值声明形态（`SetValue(LOCATION_REMOVED)`）：记录给的是常量/名字，不是函数绑定
        claimed = payload.get('const_ref') or payload.get('name')
        row['claimed_value'] = claimed
        if claimed is not None and row['source_argument'] is not None:
            if not records_attr._same_literal(row['source_argument'], claimed):
                row['status'] = 'role_argument_differs'
                return row
        row['status'] = 'agrees'
        return row
    claimed = _normalize(definition.get('function'))
    row['claimed_function'] = claimed
    actual = call['args'][0] if call['args'] else None
    if actual is not None and _normalize(actual) != claimed:
        # 参数可以是本函数里的局部别名（`local condition=Auxiliary.X`）
        parts = ptr.lstrip('/').split('/')
        function_node = index['functions'].get(parts[1]) if len(parts) > 1             else None
        alias = _local_binding(function_node, actual) if function_node else None
        row['alias_binding'] = alias
        if alias is None or _normalize(alias) != claimed:
            row['status'] = 'role_argument_differs'
            return row
    problems, detail = check_definition(record, node, sources, funcs_cache)
    row['definition'] = detail
    if problems:
        row['problems'] = problems
        row['status'] = problems[0]
        return row
    row['status'] = 'agrees'
    return row


def _check_limit(row, record, payload, call):
    args = call['args']
    if row['obligation'] == 'O-LIMIT':
        claimed = payload.get('count')
        row['claimed_count'] = claimed
        row['source_count'] = args[0] if args else None
        if claimed is not None and args:
            if str(claimed) != str(args[0]):
                row['status'] = 'count_differs'
                return row
    else:
        members = payload.get('mask_members') or []
        row['mask_members'] = members
        source_args = args[0] if args else ''
        if members:
            missing = [m for m in members if m not in source_args]
            row['mask_missing'] = missing
            if missing:
                row['status'] = 'mask_members_differ'
                return row
    row['status'] = 'agrees'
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
