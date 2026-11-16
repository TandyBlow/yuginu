# -*- coding: utf-8 -*-
"""slice_exprs — 独立提取「每个函数里调用表达式的归一签名多重集」。

层次关系：v6 验到语句骨架（种类/顺序/计数），本片再往下一层，验**表达式内容**：
每个调用点的被调形态与实参表达式（含嵌套、运算符）。参数换位、条件用错变量、
嵌套层级错位，骨架都看不出来。

口径与边界（写清楚，避免夸大）：
- 只收调用类节点（`call` / `invoke`），按源码出现次序遍历所有语句与表达式槽；
- 比较用**多重集**（排序后拼接取 sha256），因此本片不比较表达式之间的先后次序；
  语句次序已由 v6 骨架片覆盖，本片不重复也不替代它；
- 归一规则来自 `slice_norm`（两侧同一份规则）：括号透明、十六进制按整数读、
  字符串去引号；常量拼写差异不进签名。

产物是每个函数的摘要（条数 + sha256），不是全量签名（全池全量会到 GB 级）；摘要
不一致时比较阶段才对那几个函数重算细节。
"""
import hashlib

from . import lua_parse_stmt, slice_norm

SKIP_KEYS = ('text', 'line', 'span')


def _target_text(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f'{_target_text(node.get("obj"))}.{node.get("name")}'
    return node.get('text') or ''


def walk_calls(node, out):
    """遍历语句/表达式树，收集所有调用类节点的归一签名。"""
    if isinstance(node, list):
        for item in node:
            walk_calls(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') in ('call', 'invoke'):
        out.append(slice_norm.mine_sig(node))
    for key, value in node.items():
        if key in SKIP_KEYS:
            continue
        walk_calls(value, out)


def function_sigs(src):
    """顶层函数 → 调用签名列表（源码顺序）。"""
    out = {}
    for stmt in lua_parse_stmt.parse(src):
        name = None
        body = None
        if stmt.get('kind') in ('function_def', 'local_function'):
            name = stmt.get('name') or ''
            body = stmt.get('body') or []
        elif stmt.get('kind') == 'assign':
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') == 'function':
                name = _target_text((stmt.get('targets') or [{}])[0])
                body = values[0].get('body') or []
        if not name or body is None:
            continue
        sigs = []
        walk_calls(body, sigs)
        out[name] = sigs
    return out


def _canonical(sigs):
    return sorted(repr(sig).replace(' ', '') for sig in sigs)


def digest(sigs):
    """签名多重集 → (条数, sha256)。"""
    payload = chr(10).join(_canonical(sigs))
    return {'calls': len(sigs),
            'sha256': hashlib.sha256(payload.encode('utf-8')).hexdigest()}


def digests(src):
    """顶层函数 → 签名多重集摘要。"""
    return {name: digest(sigs) for name, sigs in function_sigs(src).items()}


def canonical_counts(sigs):
    """签名文本 → 出现次数（差异明细用）。"""
    out = {}
    for text in _canonical(sigs):
        out[text] = out.get(text, 0) + 1
    return out
