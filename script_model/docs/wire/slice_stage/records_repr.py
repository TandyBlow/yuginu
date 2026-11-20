# -*- coding: utf-8 -*-
"""records_repr — O-REPR-STRUCT 记录的内容对账（节点种类 + 常量/名字/字面量/运算符）。

记录的 payload 描述「这个位置是什么语法节点」：`node_kind` + 可能携带
`const_ref` / `name` / `literal` / `op` / `child_keys`。本模块把这些字段与**独立解析
的同一位置节点**逐一比对：

- 位置：`/functions/<名>/body/body/<i>/<深路径>`。深路径按 V2 的键名给出，本模块用
  一张显式键名对照表在独立 AST 上走同一条路径；走不通就记 `path_not_comparable`，
  不猜；
- 种类：独立节点的种类映射到 V2 名称后比较；
- 内容：`const_ref`/`name` 与独立节点的名字比较；`literal` 与字面量值比较；
  `op` 与运算符比较。

只读源码独立解析 + 记录字段，不读生产别的产物。
"""
from second_impl import lua_parse_stmt

KIND_MAP = {'name': 'Name', 'number': 'Lit', 'string': 'Lit',
            'literal': 'Lit', 'field': 'Field', 'index': 'Index',
            'call': 'Call', 'invoke': 'Invoke', 'binop': 'BinOp',
            'unop': 'UnOp', 'table': 'TableLit', 'function': 'FuncLit',
            'paren': 'Paren', 'vararg': 'Vararg',
            'local': 'LocalAssign', 'assign': 'Assign', 'call_stmt': 'CallStep',
            'return': 'ReturnStep', 'if': 'IfStep', 'while': 'WhileStep',
            'repeat': 'RepeatStep', 'for_num': 'ForNumStep',
            'for_in': 'ForInStep', 'do': 'DoStep', 'break': 'BreakStep',
            'goto': 'GotoStep', 'label': 'LabelStep',
            'function_def': 'FunctionDef', 'local_function': 'FunctionDef'}

# V2 键名 → 独立 AST 上可能的键名（按节点种类再细化）
KEY_ALIASES = {'values': ('values', 'exprs'), 'targets': ('names', 'targets'),
               'iter_exprs': ('exprs', 'iter', 'iter_exprs'), 'entries': ('fields',),
               'exprs': ('exprs', 'values'), 'expr': ('expr', 'inner')}


def _child(node, segment):
    """按 V2 键名/下标取独立 AST 的子节点；取不到返回 (None, False)。"""
    if isinstance(node, list):
        if segment == 'body':
            return node, True  # 独立 AST 不需要 Block 包装，`body` 段在这里恒等
        if segment in ('iter_exprs', 'entries'):
            return node, True  # 单个表达式/条目在独立 AST 里不是列表
        try:
            index = int(segment)
        except (TypeError, ValueError):
            return None, False
        return (node[index], True) if 0 <= index < len(node) else (None, False)
    if not isinstance(node, dict):
        return None, False
    if segment == 'func':
        # V2 把 `local function f() end` 记成 LocalFuncDef{name, func}；
        # 独立 AST 直接是函数节点（local_function）或 `values[0]`。
        kind = node.get('kind')
        if kind in ('local_function', 'function_def'):
            return node, True
        values = node.get('values') or []
        if kind in ('local', 'assign') and len(values) == 1 and                 values[0].get('kind') in ('function', 'function_def'):
            return values[0], True
        return None, False
    if segment in ('start', 'stop', 'step') and node.get('kind') == 'for_num':
        # V2 的数值 for 用 var/start/stop/step；独立 AST 存在 `exprs` 列表里。
        exprs = node.get('exprs') or []
        slot = {'start': 0, 'stop': 1, 'step': 2}[segment]
        if slot < len(exprs):
            return exprs[slot], True
        return None, (segment != 'step')
    if segment == 'stop':
        # 其余场合：V2 的 break 节点带 `stop` 子键，独立 AST 的 break 节点自身就是该位置。
        return node, True
    for key in KEY_ALIASES.get(segment, (segment,)):
        if key in node:
            value = node[key]
            if segment in ('iter_exprs', 'entries') and isinstance(value, dict):
                return [value], True  # V2 是列表，独立 AST 存单节点
            return value, True
        # V2 用 Block 包一层（`body/body/N`），独立 AST 直接是语句列表：
        # 第二个 `body` 段在这里做恒等，交给下一个数字下标取元素。
        if segment == 'body' and isinstance(node.get('body'), list):
            return node['body'], True
    return None, False


def resolve_path(node, segments):
    """按 V2 风格路径在独立 AST 上定位节点。"""
    current = node
    for segment in segments:
        current, ok = _child(current, segment)
        if not ok:
            return None
    return current


def mine_statements(src):
    """→ {(函数名, 语句序号): 独立语句节点}。"""
    out = {}
    for stmt in lua_parse_stmt.parse(src):
        name = None
        body = None
        if stmt.get('kind') in ('function_def', 'local_function'):
            name = stmt.get('name') or ''
            body = stmt.get('body') or []
        elif stmt.get('kind') == 'assign':
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                target = (stmt.get('targets') or [{}])[0]
                name = target.get('name') if target.get('kind') == 'name' \
                    else (target.get('text') or '')
                body = values[0].get('body') or []
        if not name or body is None:
            continue
        for index, statement in enumerate(body):
            out[(name, index)] = statement
    return out


def mine_top_statements(src, include_assign_functions=True):
    """顶层语句节点列表。

    生产把 `X=function() end` 留在 `top_body` 里（例如 `utility.lua` 的
    `Auxiliary.GCheckAdditional`），所以默认也把它算作顶层语句——记录指针按生产的
    序号走，排除它会让其后所有顶层序号错位。`include_assign_functions=False`
    可回到「只算非函数赋值」的口径（骨架切片用）。
    """
    out = []
    for stmt in lua_parse_stmt.parse(src):
        if stmt.get('kind') in ('function_def', 'local_function'):
            continue
        if stmt.get('kind') == 'assign' and not include_assign_functions:
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                continue
        out.append(stmt)
    return out


def _segments(ptr):
    parts = (ptr or '').lstrip('/').split('/')
    if len(parts) < 5 or parts[0] != 'functions' or parts[2] != 'body' or \
            parts[3] != 'body':
        return None, None, None
    try:
        index = int(parts[4])
    except ValueError:
        return None, None, None
    return parts[1], index, parts[5:]


def _literal_value(node):
    kind = node.get('kind')
    if kind == 'number':
        return node.get('value')
    if kind == 'literal':
        return node.get('value')
    if kind == 'string':
        return node.get('text')
    return None


def check_record(path, record, statements, top_statements=None):
    row = {'path': path, 'id': record.get('id'),
           'ptr': (record.get('evidence') or {}).get('source_ptr')}
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    name, index, tail = _segments(row['ptr'])
    if name is None:
        parts = (row['ptr'] or '').lstrip('/').split('/')
        if len(parts) >= 3 and parts[0] == 'top_body' and parts[1] == 'body':
            try:
                top_index = int(parts[2])
            except ValueError:
                row['status'] = 'not_statement_scoped'
                return row
            tops = top_statements or []
            if top_index >= len(tops):
                row['status'] = 'top_index_out_of_range'
                return row
            statement = tops[top_index]
            tail = parts[3:]
        else:
            row['status'] = 'not_statement_scoped'
            return row
    else:
        statement = statements.get((name, index))
    if statement is None:
        row['status'] = 'statement_missing_in_independent'
        return row
    node = resolve_path(statement, tail)
    if node is None:
        row['status'] = 'path_not_comparable'
        row['tail'] = tail
        return row
    claimed_kind = payload.get('node_kind')
    mine_kind = KIND_MAP.get(node.get('kind'), node.get('kind'))
    if tail and tail[-1] == 'func' and node.get('kind') in (
            'local_function', 'function_def', 'function'):
        # V2 在 `func` 位置记 FuncLit；独立侧这里的节点是函数定义/字面量
        mine_kind = 'FuncLit'
    row['claimed_kind'] = claimed_kind
    row['independent_kind'] = mine_kind
    if claimed_kind != mine_kind:
        row['status'] = 'kind_differs'
        return row
    mismatched = []
    if payload.get('const_ref') is not None:
        source_const = node.get('method') if node.get('kind') == 'invoke'             else node.get('name')
        if source_const != payload['const_ref']:
            mismatched.append({'field': 'const_ref',
                               'claimed': payload['const_ref'],
                               'source': source_const})
    if payload.get('name') is not None:
        # V2 的 Invoke 把方法名放在 `name` 里，独立 AST 放在 `method` 里。
        source_name = node.get('method') if node.get('kind') == 'invoke'             else node.get('name')
        if source_name != payload['name']:
            mismatched.append({'field': 'name', 'claimed': payload['name'],
                               'source': source_name})
    if payload.get('literal') is not None:
        source_literal = _literal_value(node)
        if source_literal is None or str(source_literal) != \
                str(payload['literal']):
            mismatched.append({'field': 'literal',
                               'claimed': payload['literal'],
                               'source': source_literal})
    if payload.get('op') is not None:
        if node.get('op') != payload['op']:
            mismatched.append({'field': 'op', 'claimed': payload['op'],
                               'source': node.get('op')})
    row['field_mismatches'] = mismatched
    row['status'] = 'args_differ' if mismatched else 'agrees'
    return row


def _mutate_payload(record, **changes):
    import copy
    mutated = copy.deepcopy(record)
    payload = mutated['representations'][0]['payload']
    for key, value in changes.items():
        payload[key] = value
    return mutated


def negative_claim_kind(record, statements, top_statements=None):
    """把记录声称的节点种类改成不相干的种类 → 必须报 `kind_differs`。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    claimed = payload.get('node_kind') or 'Invoke'
    mutated = _mutate_payload(record, node_kind='InventedStep')
    row = check_record('script/x.lua', mutated, statements, top_statements)
    return {'name': 'claim_kind', 'before': claimed,
            'after': 'InventedStep', 'expected': 'kind_differs',
            'detected': row['status'] == 'kind_differs',
            'observed': row['status']}


def negative_change_literal(record, statements, top_statements=None):
    """把记录声称的字面量/常量改掉 → 必须报 `args_differ`（该记录原本一致）。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    base = check_record('script/x.lua', record, statements, top_statements)
    if base['status'] != 'agrees':
        return {'name': 'change_literal', 'detected': False,
                'skipped': 'base_record_not_agrees', 'observed': base['status']}
    if payload.get('const_ref') is not None:
        mutated = _mutate_payload(record, const_ref=str(payload['const_ref'])
                                  + '_X')
        before = payload['const_ref']
    elif payload.get('name') is not None:
        mutated = _mutate_payload(record, name=str(payload['name']) + '_X')
        before = payload['name']
    elif payload.get('literal') is not None:
        mutated = _mutate_payload(record, literal=str(payload['literal']) + 'X')
        before = payload['literal']
    else:
        return {'name': 'change_literal', 'detected': False,
                'skipped': 'no_literal_field', 'observed': base['status']}
    row = check_record('script/x.lua', mutated, statements, top_statements)
    return {'name': 'change_literal', 'before': before,
            'after': str(before) + '_X', 'expected': 'args_differ',
            'detected': row['status'] == 'args_differ',
            'observed': row['status']}


def _payload(record):
    return (record.get('representations') or [{}])[0].get('payload') or {}


def run_negatives(path, records, statements, top_statements=None):
    """挑**能注入错误**的记录做控制：种类控制任选一条，字面量控制要选带字面量字段的。"""
    cases = {}
    agree_records = [r for r in records
                     if check_record(path, r, statements,
                                     top_statements)['status'] == 'agrees']
    if agree_records:
        case = negative_claim_kind(agree_records[0], statements, top_statements)
        cases[f"claim_kind@{path}"] = case
    for record in agree_records:
        payload = _payload(record)
        if any(payload.get(key) is not None
               for key in ('const_ref', 'name', 'literal')):
            case = negative_change_literal(record, statements, top_statements)
            cases[f"change_literal@{path}"] = case
            break
    else:
        cases[f"change_literal@{path}"] = {
            'name': 'change_literal', 'detected': False,
            'status': 'no_fixture',
            'reason': 'no_agreeing_record_with_literal_field'}
    return cases


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    return {'records': len(rows), 'statuses': dict(sorted(statuses.items())),
            'agrees': statuses.get('agrees', 0)}
