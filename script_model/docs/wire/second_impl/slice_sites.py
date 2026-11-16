# -*- coding: utf-8 -*-
"""slice_sites — 从独立 AST 提取校准切片位点（G-dynamic / G-review 形状）。

只做语法事实，不做推断。每个位点记录：
- 形状（call_of_call / index_call / field_call / method_call）；
- 逐字原文（被调表达式、每个实参文本、整条调用文本）与源行号；
- 词法上下文：所属函数名与形参、外层 if 条件（按嵌套顺序逐字）、条件内标记、
  循环深度。

「实参表达式逐字原文」是本切片的核心载荷：两实现对齐时比的是这些文本与顺序，
不是函数名集合或调用数量。
"""
from . import lua_parse_stmt

FUNC_NODES = ('function_def', 'local_function')


def _text(node):
    return node.get('text', '') if isinstance(node, dict) else ''


def _walk(node, ctx, out):
    """递归：收集全部调用位点，同时维护函数/条件/循环上下文。"""
    if isinstance(node, list):
        for item in node:
            _walk(item, ctx, out)
        return
    if not isinstance(node, dict):
        return
    kind = node.get('kind')
    if kind in FUNC_NODES:
        inner = dict(ctx, function=node.get('name'),
                     params=list(node.get('params') or []))
        if node.get('method'):
            inner['params'] = ['self'] + inner['params']
        _walk(node.get('body') or [], inner, out)
        return
    if kind == 'if':
        for branch in node.get('branches') or []:
            cond_node = branch.get('cond')
            cond = _text(cond_node)
            _walk(cond_node, dict(ctx, in_condition=cond), out)
            _walk(branch.get('body') or [],
                  dict(ctx, conditions=ctx['conditions'] + [cond],
                       in_condition=None), out)
        if node.get('orelse') is not None:
            _walk(node['orelse'], dict(ctx, conditions=ctx['conditions'] +
                                       ['else'], in_condition=None), out)
        return
    if kind in ('while', 'repeat', 'for_num', 'for_in'):
        for expr in [node.get('cond')] + list(node.get('exprs') or []):
            _walk(expr, ctx, out)
        cond = _text(node.get('cond')) or ' / '.join(
            _text(e) for e in node.get('exprs') or [])
        _walk(node.get('body') or [],
              dict(ctx, conditions=ctx['conditions'] + [cond],
                   loops=ctx['loops'] + 1, in_condition=None), out)
        return
    if kind in ('call', 'invoke'):
        record = _site(node, ctx)
        if record is not None:
            out.append(record)
        for arg in node.get('args') or []:
            _walk(arg, ctx, out)
        target = node.get('callee') if kind == 'call' else node.get('obj')
        if isinstance(target, dict):
            _walk(target, ctx, out)  # 内层被调表达式与实参同样是位点
        return
    for key, value in node.items():
        if key == 'text':
            continue
        _walk(value, ctx, out)


def _site(call, ctx):
    """一个调用节点 → 位点记录（含形状、逐字原文与上下文）。"""
    args = [{'index': i, 'text': _text(arg), 'line': arg.get('line'),
             'kind': arg.get('kind')}
            for i, arg in enumerate(call.get('args') or [])]
    base = {'line': call.get('line'), 'function': ctx.get('function'),
            'params': ctx.get('params') or [],
            'conditions': list(ctx.get('conditions') or []),
            'in_condition': ctx.get('in_condition'),
            'loops': ctx.get('loops') or 0,
            'call_text': call.get('text'), 'args': args}
    if call.get('kind') == 'invoke':
        base.update(shape='method_call', receiver=_text(call.get('obj')),
                    method=call.get('method'))
        return base
    callee = call.get('callee') or {}
    ckind = callee.get('kind')
    if ckind == 'call':
        base.update(shape='call_of_call', callee_text=_text(callee),
                    inner_callee_text=_text(callee.get('callee')),
                    inner_arg_texts=[_text(a) for a in
                                     (callee.get('args') or [])])
        return base
    if ckind == 'index':
        base.update(shape='index_call', callee_text=_text(callee),
                    inner_callee_text=_text(callee.get('obj')),
                    inner_key_text=_text(callee.get('key')))
        return base
    if ckind == 'field':
        base.update(shape='field_call', receiver=_text(callee.get('obj')),
                    method=callee.get('name'),
                    callee_text=_text(callee))
        return base
    if ckind == 'name':
        base.update(shape='name_call', receiver='', method=callee.get('name'),
                    callee_text=_text(callee))
        return base
    return None


def sites_of(src):
    """一份源码 → 全部调用位点（含形状与上下文）。"""
    body = lua_parse_stmt.parse(src)
    out = []
    _walk(body, {'function': None, 'params': [], 'conditions': [],
                 'in_condition': None, 'loops': 0}, out)
    return out


def slice_sites(src, methods, receivers=('Duel',)):
    """只保留本切片关心的位点：三种动态形状 + 指定接收者的指定方法。"""
    kept = []
    for site in sites_of(src):
        if site['shape'] in ('call_of_call', 'index_call'):
            kept.append(site)
        elif site['shape'] in ('field_call', 'method_call') and \
                site['method'] in methods and site['receiver'] in receivers:
            kept.append(site)
    return kept


def call_nodes(src):
    """独立 AST 里的全部调用节点（签名比较用；与位点记录分开）。"""
    body = lua_parse_stmt.parse(src)
    out = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get('kind') in ('call', 'invoke'):
            out.append(node)
        for key, value in node.items():
            if key != 'text':
                walk(value)

    walk(body)
    return out
