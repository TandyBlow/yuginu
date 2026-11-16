# -*- coding: utf-8 -*-
"""slice_registrations — 独立提取「效果注册点」（谁把哪个效果挂到谁身上）。

为什么单独一片：效果的**归属**由注册点决定——`c:RegisterEffect(e1)` 是把 e1 挂到卡
c 上，`Duel.RegisterEffect(e1,tp)` 是挂到玩家侧。注册点认错，后面所有触发判定都会
挂到错的主体上。生产 V2 的每个效果记录带 `register` 列表（`via` + `target`），本片
只凭源码独立算出同一批事实再对账。

判据只用源码形态：
- 方法调用 `.method == RegisterEffect`（接收者即挂载主体，实参即被挂效果）；
- 普通调用 `.callee` 为 `Field(Name(Duel|Effect), 'RegisterEffect')`。
被挂效果的标识：实参若是同作用域里已由 `Effect.CreateEffect`/Clone/辅助工厂创建的
变量，就用它的身份；否则记为「表达式文本」，不猜它是什么。
"""
from . import lua_parse_stmt
from . import slice_effects_ast as ast_mod

REGISTER_METHOD = 'RegisterEffect'


def _receiver_text(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f'{_receiver_text(node.get("obj"))}.{node.get("name")}'
    if node.get('kind') == 'index':
        return f'{_receiver_text(node.get("obj"))}[{node.get("text")}]'
    return node.get('text') or ''


def _via_text(call):
    if call.get('kind') == 'invoke':
        return f'{_receiver_text(call.get("obj"))}:{call.get("method")}'
    callee = call.get('callee') or {}
    return _receiver_text(callee)


def _is_register(call):
    if call.get('kind') == 'invoke':
        return call.get('method') == REGISTER_METHOD
    if call.get('kind') != 'call':
        return False
    callee = call.get('callee') or {}
    if callee.get('kind') != 'field':
        return False
    obj = callee.get('obj') or {}
    return (callee.get('name') == REGISTER_METHOD and
            obj.get('kind') == 'name' and obj.get('name') in ('Duel', 'Effect'))


EXPR_SLOTS = ('values', 'targets', 'exprs', 'cond', 'iter', 'step', 'limit',
              'expr', 'call', 'args', 'inner', 'lhs', 'rhs', 'obj', 'key')


def _own_calls(stmt):
    """只取该语句**自身表达式槽**里的调用，不进入嵌套块体。

    否则 `if` 容器与其内部语句会把同一个注册点各数一遍（重复计数）。
    """
    out = []
    for key in EXPR_SLOTS:
        value = stmt.get(key)
        if isinstance(value, list):
            for item in value:
                ast_mod._calls(item, out)
        elif isinstance(value, dict):
            ast_mod._calls(value, out)
    # if/elseif 的条件挂在 branches[i].cond 上；只取条件，不进入分支体。
    for branch in stmt.get('branches') or []:
        if isinstance(branch, dict) and branch.get('cond') is not None:
            ast_mod._calls(branch['cond'], out)
    return out


def registrations(src, ast=None):
    """→ 注册点列表：作用域、被挂效果标识、挂载主体、via 文本、行号。"""
    facts = []
    for scope, stmt in _pairs(src, ast):
        for call in _own_calls(stmt):
            if not _is_register(call):
                continue
            args = call.get('args') or []
            effect_arg = args[0] if args else {}
            facts.append({
                'scope': scope,
                'effect_var': (effect_arg.get('name') if
                               effect_arg.get('kind') == 'name' else None),
                'effect_text': effect_arg.get('text') or '',
                'receiver': (_receiver_text(call.get('obj')) if
                             call.get('kind') == 'invoke' else 'Duel'),
                # `Duel.RegisterEffect(ef,tp)` 的挂载主体是第二个实参（玩家侧），
                # 不是 Duel 本身；这一条按 API 语义读，不查任何名单。
                'target': (_receiver_text(call.get('obj')) if
                           call.get('kind') == 'invoke' else
                           (args[1].get('text') if len(args) > 1 else '')),
                'via': _via_text(call),
                'line': call.get('line') or 0,
                'arg_count': len(args),
            })
    return facts


def _pairs(src, ast=None):
    out = []
    ast_mod._walk(ast if ast is not None else lua_parse_stmt.parse(src), out,
                  None)
    return out


def identities(effect_facts):
    """效果事实 → {(作用域, 变量): [(创建行, 身份标签), ...]}（按行排序）。

    同一作用域同名变量多次创建时，注册点要落到**最近的前一次创建**上；
    只按变量名折叠会把两个效果的错误混在一起。
    """
    from . import slice_effects
    out = {}
    for fact in effect_facts:
        key = (fact['scope'], fact['effect_var'])
        out.setdefault(key, []).append(
            (fact['creation_line'], slice_effects.node_label(fact)))
    for rows in out.values():
        rows.sort()
    return out


def _label_for(key, line, effect_identities):
    """按行号找最近的前一次创建；找不到更早的创建就取最早的一次。"""
    rows = effect_identities.get(key)
    if not rows:
        return None
    chosen = rows[0][1]
    for creation_line, label in rows:
        if creation_line <= line:
            chosen = label
        else:
            break
    return chosen


def by_effect(facts, effect_identities):
    """把注册点按被挂效果聚合；身份来自同作用域的效果创建事实。

    `effect_identities`：`identities()` 的返回值；找不到创建事实的实参记
    `unresolved:<文本>`，不猜。
    """
    grouped = {}
    for fact in facts:
        key = (fact['scope'], fact['effect_var'])
        label = None
        if fact['effect_var'] is not None:
            label = _label_for(key, fact['line'], effect_identities)
        if label is None:
            label = (f"unresolved:{fact['effect_text']}"
                     if fact['effect_var'] else
                     f"expression:{fact['effect_text']}")
        grouped.setdefault(label, []).append(
            {'via': fact['via'], 'target': fact['target'],
             'line': fact['line']})
    for rows in grouped.values():
        rows.sort(key=lambda r: r['line'])
    return grouped


def summarize(facts):
    receivers = {}
    for fact in facts:
        receivers[fact['receiver']] = receivers.get(fact['receiver'], 0) + 1
    return {'registrations': len(facts),
            'receivers': dict(sorted(receivers.items())),
            'unresolved_effect_args': sum(1 for f in facts
                                          if f['effect_var'] is None)}
