# -*- coding: utf-8 -*-
"""records_attr — O-DECL-ATTR 与 O-IDENT 记录的内容对账。

两种记录的可核对内容不同，分开说：

**O-DECL-ATTR（装配动作）**：记录指向一条调用语句，payload 给出 `arg`（常量/名字/
字面量）与 `role`。可核对的是：
- 该语句在独立解析里确实是**方法调用**（装配动作的形态）；
- `arg.const_ref` / `arg.name` 与该实参在源码里的逐字文本一致；
- `arg.literal` 与源码字面量值一致。

**O-IDENT（身份绑定）**：记录给出 `chain`（一串指针）与 `recv_kind`。可核对的是：
- chain 每一环在独立解析上都能定位；
- chain 的第一环是**局部赋值**（`local x = ...`），即绑定起点；
- `recv_kind` 为 `Effect` 时，该绑定的右值确实是效果创建/克隆/工厂（否则不判，
  记 `recv_kind_unchecked`）——这一条只对「能判的形态」给出结论。

判据全部来自源码独立解析 + 记录字段，不读生产别的产物。
"""
import json
import pathlib

from second_impl import lua_parse_stmt

from . import records_repr, records_scope

KIND_MAP = records_repr.KIND_MAP
CONTRACT_DIR = (pathlib.Path(__file__).resolve().parents[1]
                / 'closure_contract')
_PARAM_KINDS = {}


def param_kinds():
    """冻结合同 A-3：身份规则的形参种类表（按参数名）。"""
    if 'rules' not in _PARAM_KINDS:
        data = json.loads((CONTRACT_DIR / 'criteria.json')
                          .read_text('utf-8'))
        _PARAM_KINDS['rules'] = {
            rule['id']: rule.get('param_kinds') or {}
            for rule in data.get('identity_rules_v2') or []}
    return _PARAM_KINDS['rules']


def _statements(src):
    return records_repr.mine_statements(src)


def _functions(src):
    out = {}
    for node in lua_parse_stmt.parse(src):
        if node.get('kind') == 'function_def' and node.get('name'):
            out[node['name']] = node
    return out


def _resolve(statement, tail):
    return records_repr.resolve_path(statement, tail)


def _segments(ptr):
    return records_repr._segments(ptr)


def _literal_arg_text(statement, tail):
    """指针指向的实参在源码里的文本（用于 const_ref/name 比较）。"""
    node = _resolve(statement, tail)
    if node is None:
        return None
    if node.get('kind') == 'name':
        return node.get('name')
    if node.get('kind') in ('number', 'string', 'literal'):
        return node.get('value') if node.get('kind') != 'string' \
            else node.get('text')
    return None


def _number(text):
    """把数字字面量按值解析（`0xff` 与 `255` 同值）；非数字返回 None。"""
    if isinstance(text, bool) or text is None:
        return None
    if isinstance(text, (int, float)):
        return text
    text = str(text).strip()
    try:
        return int(text, 0)
    except (TypeError, ValueError):
        try:
            return float(text)
        except (TypeError, ValueError):
            return None


TRUE_WORDS = ('true',)
FALSE_WORDS = ('false',)


def _unquote(text):
    text = str(text)
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
        return text[1:-1]
    return text


def _same_literal(actual, claimed):
    """字面量比较：数字按值比、布尔按真假比、字符串去掉引号比，其他按文本比。"""
    if isinstance(claimed, bool):
        text = str(actual).strip().lower()
        return (claimed and text == 'true') or (not claimed and text == 'false')
    actual_number = _number(actual)
    claimed_number = _number(claimed)
    if actual_number is not None and claimed_number is not None:
        return actual_number == claimed_number
    return actual is not None and _unquote(actual) == _unquote(claimed)


def _is_effect_rhs(node, function_node=None, line=0, depth=0):
    """右值能否**由源码证明**新建了效果对象 → True / False / None（证不出）。

    `Clone` 只是方法名：`Group.CreateGroup()` 的返回值也能 `:Clone()`，
    `Unrelated.CreateEffect()` 也叫 CreateEffect。所以这里按接收者身份判：

    - `Effect.CreateEffect(...)` / `Effect.Clone(x)`：接收者必须是未遮蔽的
      `Effect` 命名空间（参数或同名局部即视为遮蔽 → 证不出）；
    - `x:Clone()`：`x` 在使用点之前的最近局部绑定本身要能证明是效果对象；
    - 其它（裸 `CreateEffect(...)`、`f():Clone()`、索引接收者）→ 证不出。

    证明链最多 4 层，够覆盖 `e1=CreateEffect` → `e2=e1:Clone()` → `e3=e2:Clone()`。
    """
    if depth > 4 or not isinstance(node, dict):
        return None
    kind = node.get('kind')
    if kind == 'invoke' and node.get('method') == 'Clone':
        obj = node.get('obj') or {}
        if obj.get('kind') != 'name':
            return None
        return _proven_effect_local(function_node, obj.get('name'),
                                    line, depth + 1)
    if kind == 'call':
        callee = node.get('callee') or {}
        if callee.get('kind') != 'field':
            return None                      # 裸 `CreateEffect(...)`：无证据
        obj = callee.get('obj') or {}
        if obj.get('kind') != 'name':
            return None
        if obj.get('name') != 'Effect':
            return False                     # `Unrelated.CreateEffect(...)`
        if records_scope.shadowed(function_node, 'Effect', line):
            return None                      # `Effect` 被遮蔽，证明不出
        name = callee.get('name')
        if name in ('CreateEffect', 'GlobalEffect'):
            return True
        if name == 'Clone':
            args = node.get('args') or []
            if not args or (args[0] or {}).get('kind') != 'name':
                return None
            return _proven_effect_local(function_node,
                                        args[0].get('name'), line, depth + 1)
        return False
    return False


def _proven_effect_local(function_node, name, line, depth):
    """局部绑定的值能否证明是效果对象；参数/无绑定 → 证不出。"""
    if not name or function_node is None or depth > 4:
        return None
    hit = records_scope.binding(function_node, name, line)
    if hit is None:
        return None
    bind_line, rhs = hit
    return _is_effect_rhs(rhs, function_node, bind_line, depth)


def check_decl_attr(path, record, statements):
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-DECL-ATTR',
           'ptr': (record.get('evidence') or {}).get('source_ptr')}
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    name, index, tail = _segments(row['ptr'])
    if name is None:
        row['status'] = 'not_statement_scoped'
        return row
    statement = statements.get((name, index))
    if statement is None:
        row['status'] = 'statement_missing_in_independent'
        return row
    node = _resolve(statement, tail)
    if node is None:
        row['status'] = 'path_not_comparable'
        return row
    if node.get('kind') != 'invoke':
        row['status'] = 'not_an_assembly_call'
        row['independent_kind'] = KIND_MAP.get(node.get('kind'))
        return row
    arg = payload.get('arg') or {}
    slot_ptr = (arg.get('parent_struct') or {}).get('slot_ptr') or ''
    if slot_ptr:
        # 有结构定位就按它取实参；没有（literal 形态）时记录指的是本语句的第一个实参
        slot_tail = slot_ptr.lstrip('/').split('/')[5:]
        actual = _literal_arg_text(statement, slot_tail)
    else:
        args = node.get('args') or []
        actual = _literal_arg_text(statement, tail + ['args', '0'])             if args else None
        row['slot'] = 'first_argument' if args else 'no_argument' 
    mismatched = []
    if arg.get('const_ref') is not None and actual != arg['const_ref']:
        mismatched.append({'field': 'const_ref', 'claimed': arg['const_ref'],
                           'source': actual})
    if arg.get('name') is not None and actual != arg['name']:
        mismatched.append({'field': 'name', 'claimed': arg['name'],
                           'source': actual})
    if arg.get('literal') is not None:
        if not _same_literal(actual, arg['literal']):
            mismatched.append({'field': 'literal', 'claimed': arg['literal'],
                               'source': actual})
    row['field_mismatches'] = mismatched
    row['status'] = 'args_differ' if mismatched else 'agrees'
    return row


def _locate(link, statements, top_statements, functions):
    """定位链上一环；返回 (node, statement, tail) 或 (None, reason)。

    链环有三种形态：函数本身（`/functions/<名>`）、函数体内的语句路径、顶层语句路径。
    """
    parts = (link or '').lstrip('/').split('/')
    if len(parts) == 2 and parts[0] == 'functions':
        node = functions.get(parts[1])
        return (node, None, []) if node is not None else (None, 'chain_function_missing')
    name, index, tail = _segments(link)
    if name is not None:
        statement = statements.get((name, index))
        if statement is None:
            return None, 'chain_statement_missing'
        node = _resolve(statement, tail)
        return (node, statement, tail) if node is not None             else (None, 'chain_path_not_comparable')
    if len(parts) >= 3 and parts[0] == 'top_body' and parts[1] == 'body':
        try:
            top_index = int(parts[2])
        except ValueError:
            return None, 'chain_not_statement_scoped'
        tops = top_statements or []
        if top_index >= len(tops):
            return None, 'chain_top_index_out_of_range'
        statement = tops[top_index]
        tail = parts[3:]
        node = _resolve(statement, tail)
        return (node, statement, tail) if node is not None             else (None, 'chain_path_not_comparable')
    return None, 'chain_not_statement_scoped'


STATEMENT_KINDS = ('local', 'assign', 'call_stmt', 'return', 'if', 'while',
                   'repeat', 'for_num', 'for_in', 'do', 'break', 'goto',
                   'label', 'local_function')


def _enclosing_statement(root, tail):
    """沿路径走，返回最内层「语句」节点与它到根的距离。

    `chain` 里的指针常常落在语句内部（某条件的左值、某实参），身份声明针对的是
    包住它的语句，所以要沿路径找到最内层的语句节点。
    """
    node = root
    best = root if isinstance(root, dict) and root.get('kind') in STATEMENT_KINDS         else None
    best_depth = 0
    child = None
    for depth, segment in enumerate(tail, start=1):
        child, ok = records_repr._child(node, segment)
        if not ok:
            return best, best_depth
        node = child
        if isinstance(node, dict) and node.get('kind') in STATEMENT_KINDS:
            best, best_depth = node, depth
    return best, best_depth


def _receiver_name(node):
    """表达式的接收者名字：`x:Method()` → x，`x.field` → x，裸名 → 其本身。"""
    if not isinstance(node, dict):
        return None
    kind = node.get('kind')
    if kind == 'invoke':
        return _receiver_name(node.get('obj'))
    if kind == 'field':
        return _receiver_name(node.get('obj'))
    if kind == 'index':
        return _receiver_name(node.get('obj'))
    if kind == 'name':
        return node.get('name')
    if kind == 'call_stmt':
        return _receiver_name(node.get('expr'))
    return None


def _local_names(function_node):
    names = set()

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get('kind') == 'local':
            names.update(node.get('names') or [])
        for value in node.values():
            if isinstance(value, (dict, list)):
                walk(value)

    walk(function_node.get('body'))
    return names


def records_attr_receiver(node, rule):
    """接收者名字：普通情形取 `_receiver_name`；处理者规则再找 `X:GetHandler()` 的 X。"""
    receiver = _receiver_name(node)
    if receiver is None and rule == 'IR-PARAM-HANDLER':
        receiver = _find_handler_receiver(node)
    return receiver


def _find_handler_receiver(node):
    """在子树里找 `X:GetHandler()`，返回 X 的名字（找不到返回 None）。"""
    if isinstance(node, list):
        for item in node:
            found = _find_handler_receiver(item)
            if found is not None:
                return found
        return None
    if not isinstance(node, dict):
        return None
    if node.get('kind') == 'invoke' and node.get('method') == 'GetHandler':
        return _receiver_name(node.get('obj'))
    for value in node.values():
        if isinstance(value, (dict, list)):
            found = _find_handler_receiver(value)
            if found is not None:
                return found
    return None


def _param_names(function_node):
    out = []
    for param in function_node.get('params') or []:
        out.append(param.get('name') if isinstance(param, dict) else param)
    return out


def check_ident(path, record, statements, top_statements=None, functions=None):
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-IDENT',
           'ptr': (record.get('evidence') or {}).get('source_ptr')}
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    ptr = row['ptr'] or ''
    chain = payload.get('chain') or []
    row['recv_kind'] = payload.get('recv_kind')
    row['rule_id'] = payload.get('rule_id')
    if not chain:
        row['status'] = 'empty_chain'
        return row
    located = []
    for depth, link in enumerate(chain):
        located_link = _locate(link, statements, top_statements, functions or {})
        if located_link[0] is None:
            row['status'] = located_link[1]
            row['failed_link'] = {'depth': depth, 'ptr': link}
            return row
        located.append(located_link)
    rule = payload.get('rule_id')
    head, head_statement, head_tail = located[0]
    last = located[-1][0]
    enclosing, _depth = _enclosing_statement(head_statement, head_tail)         if head_statement is not None else (None, 0)
    if rule == 'IR-LOCAL-CREATE':
        if enclosing is None or                 enclosing.get('kind') not in ('local', 'assign'):
            row['status'] = 'chain_head_not_binding'
            row['enclosing_kind'] = (enclosing or {}).get('kind')
            return row
        function_node = located[0][0] if isinstance(located[0][0], dict) and             located[0][0].get('kind') in ('function_def', 'local_function')             else None
        if function_node is None:
            parts = ptr.lstrip('/').split('/')
            function_node = (functions or {}).get(parts[1])                 if len(parts) > 1 else None
        creation_line = (enclosing.get('line') or head.get('line') or 0)
        verdict = _is_effect_rhs(head, function_node, creation_line)
        if payload.get('recv_kind') != 'Effect':
            row['status'] = 'recv_kind_unchecked'
            row['reason'] = 'declared_receiver_not_effect'
            return row
        if verdict is None:
            row['status'] = 'recv_kind_unchecked'
            row['reason'] = 'creation_receiver_unproven'
            return row
        if not verdict:
            row['status'] = 'recv_kind_differs'
            row['reason'] = 'creation_receiver_not_effect'
            return row
        local_name = (enclosing.get('names')
                      or [node.get('name') for node in
                          (enclosing.get('targets') or [])] or [None])[0]
        receiver = _receiver_name(last)
        row['local_name'] = local_name
        row['receiver'] = receiver
        if receiver is not None and local_name is not None and                 receiver != local_name:
            row['status'] = 'receiver_differs'
            return row
        row['status'] = 'agrees'
        return row
    if rule in ('IR-PARAM-SELF', 'IR-PARAM-HANDLER'):
        function_node = located[0][0]
        if not (isinstance(function_node, dict) and function_node.get('kind')
                in ('function_def', 'local_function')):
            parts = ptr.lstrip('/').split('/')
            function_node = (functions or {}).get(parts[1])                 if len(parts) > 1 else None
        params = records_scope.params(function_node)
        receiver = records_attr_receiver(last, rule)
        row['receiver'] = receiver
        row['params'] = params
        if receiver is None:
            row['status'] = 'rule_unchecked'
            row['reason'] = 'receiver_not_a_name'
            return row
        target_line = last.get('line') or 0
        row['target_line'] = target_line
        # 只证明「名字在作用域里有依据」，不证明它的值/类型：
        # 参数与局部绑定都无法仅凭源码断言运行时种类，因此记为未判。
        if receiver in params:
            expected = (param_kinds().get(rule) or {}).get(receiver)
            if expected is not None:
                if rule == 'IR-PARAM-SELF' and params[0] != receiver:
                    row['status'] = 'rule_unchecked'
                    row['reason'] = 'param_not_first'
                    return row
                row['expected_kind'] = expected
                row['grounding'] = 'contract_abi'
                row['status'] = ('agrees' if payload.get('recv_kind')
                                 == expected else 'recv_kind_differs')
                return row
            row['status'] = 'receiver_grounded_only'
            row['grounding'] = 'parameter'
            row['reason'] = 'parameter_kind_not_in_source'
            return row
        visible = records_scope.visible_locals(function_node, target_line)
        if receiver in visible:
            row['status'] = 'receiver_grounded_only'
            row['grounding'] = 'local'
            row['reason'] = 'local_binding_kind_not_proven'
            return row
        row['status'] = 'receiver_unbound'
        return row
    # IR-ALIAS / IR-LOCAL-QUERY：接收者身份需要别名/查询流分析，本模块不给结论，
    # 只确认链在源码上可定位。
    row['status'] = 'chain_located_rule_unchecked'
    return row


def summarize(rows):
    statuses = {}
    by_obligation = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
        bucket = by_obligation.setdefault(row['obligation'], {})
        bucket[row['status']] = bucket.get(row['status'], 0) + 1
    return {'records': len(rows),
            'statuses': dict(sorted(statuses.items())),
            'by_obligation': {key: dict(sorted(value.items()))
                              for key, value in sorted(by_obligation.items())},
            'agrees': statuses.get('agrees', 0)}


def _copy(record):
    import copy
    return copy.deepcopy(record)


def negative_wrong_literal(record, statements, top_statements=None,
                           functions=None):
    """把 O-DECL-ATTR 声称的字面量改掉 → 必须报 `args_differ`。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    arg = payload.get('arg') or {}
    base = check_decl_attr('script/x.lua', record, statements)
    if base['status'] != 'agrees':
        return {'name': 'wrong_literal', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    if arg.get('literal') is None:
        return {'name': 'wrong_literal', 'detected': False,
                'status': 'no_fixture', 'reason': 'record_has_no_literal'}
    mutated = _copy(record)
    mutated['representations'][0]['payload']['arg']['literal'] = \
        str(arg['literal']) + '7'
    row = check_decl_attr('script/x.lua', mutated, statements)
    return {'name': 'wrong_literal', 'before': arg['literal'],
            'after': str(arg['literal']) + '7', 'expected': 'args_differ',
            'detected': row['status'] == 'args_differ',
            'observed': row['status']}


def negative_corrupt_chain(record, statements, top_statements=None,
                           functions=None):
    """把 O-IDENT 链上最后一环的末段改成不存在的下标 → 必须报路径不可比。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    chain = payload.get('chain') or []
    base = check_ident('script/x.lua', record, statements, top_statements,
                       functions)
    if base['status'] != 'agrees' or not chain:
        return {'name': 'corrupt_chain', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    mutated = _copy(record)
    links = mutated['representations'][0]['payload']['chain']
    links[-1] = links[-1].rstrip('/') + '/999'
    row = check_ident('script/x.lua', mutated, statements, top_statements,
                      functions)
    return {'name': 'corrupt_chain', 'before': chain[-1],
            'after': links[-1], 'expected': 'chain_path_not_comparable',
            'detected': row['status'] in ('chain_path_not_comparable',
                                          'chain_statement_missing'),
            'observed': row['status']}


def run_negatives(path, records, statements, top_statements=None,
                  functions=None):
    """从本来一致的记录里挑样本注入错误；没有可注入对象就如实记 `no_fixture`。"""
    cases = {}
    attr = [r for r in records if r['obligation'] == 'O-DECL-ATTR'
            and check_decl_attr(path, r, statements)['status'] == 'agrees']
    ident = [r for r in records if r['obligation'] == 'O-IDENT'
             and check_ident(path, r, statements, top_statements,
                             functions)['status'] == 'agrees']
    lit = [r for r in attr
           if ((r['representations'][0]['payload'] or {}).get('arg') or {})
           .get('literal') is not None]
    if lit:
        cases[f'wrong_literal@{path}'] = negative_wrong_literal(
            lit[0], statements, top_statements, functions)
    else:
        cases[f'wrong_literal@{path}'] = {
            'name': 'wrong_literal', 'detected': False, 'status': 'no_fixture',
            'reason': 'no_agreeing_attr_record_with_literal'}
    if ident:
        cases[f'corrupt_chain@{path}'] = negative_corrupt_chain(
            ident[0], statements, top_statements, functions)
    else:
        cases[f'corrupt_chain@{path}'] = {
            'name': 'corrupt_chain', 'detected': False, 'status': 'no_fixture',
            'reason': 'no_agreeing_ident_record'}
    return cases
