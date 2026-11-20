# -*- coding: utf-8 -*-
"""payload_types — 把冻结合同的载荷类型串解析成可执行校验。

`field_contract.json` 的 `payload_types` 用一串小语法描述每个载荷的字段与类型，例如：

```
{node_kind: str, child_keys: array<str>, op: str|null,
 literal: str|int|float|bool|null, const_ref: str|null, name: str|null}
```

原来的核验只检查「键名 ⊆ 合同键集」，**不看值类型**：`child_keys: 3`、`chain: "x"`、
`slot: "0"` 这类错型都能过。这个模块把类型串解析成 AST 并逐值校验，纯只读合同，不引入
生产实现。

支持的类型（合同里实际出现的）：`str`、`int`、`float`、`bool`、`null`、`hex64`、
`enum{A|B}`、`array<T>`、`T|null`、`{k: T, ...}`、以及类型后面的括号注解
（`str(ptr)`、`array<str>(ptr 序列，≥1)`）——注解忽略，只校验结构。
"""
import json

SCALARS = {
    'str': lambda value: isinstance(value, str),
    'int': lambda value: isinstance(value, int) and not isinstance(value, bool),
    'float': lambda value: isinstance(value, float),
    'bool': lambda value: isinstance(value, bool),
    'null': lambda value: value is None,
    'hex64': lambda value: isinstance(value, str) and len(value) == 64
                          and all(ch in '0123456789abcdef' for ch in value),
}


def _strip_annotation(text):
    """去掉类型串的注解：括号注解 `str(ptr)` 与分号后的散文。"""
    depth = 0
    for index, ch in enumerate(text):
        if ch in '(<{[':
            if ch == '(' and depth == 0:
                return text[:index].strip()
            depth += 1
        elif ch in ')>}]':
            depth -= 1
        elif ch in '；;' and depth == 0:
            return text[:index].strip()
    return text.strip()


def parse(spec):
    """类型串 → AST；不认识就返回 None（由调用方决定是否报错）。"""
    text = (spec or '').strip()
    if not text:
        return None
    text = _strip_annotation(text)
    # 顶层 union：`a|b|c`（只在 depth==0 处切）
    parts, depth, start = [], 0, 0
    for index, ch in enumerate(text):
        if ch in '<{(':
            depth += 1
        elif ch in '>})':
            depth -= 1
        elif ch == '|' and depth == 0:
            parts.append(text[start:index])
            start = index + 1
    if parts:
        parts.append(text[start:])
        return {'kind': 'union',
                'options': [parse(part) for part in parts if part.strip()]}
    if text.startswith('array<') and text.endswith('>'):
        return {'kind': 'array', 'item': parse(text[len('array<'):-1])}
    if text.startswith('enum{') and text.endswith('}'):
        members = [member.strip() for member in text[len('enum{'):-1].split('|')]
        return {'kind': 'enum', 'members': members}
    if text.startswith('{') and text.endswith('}'):
        return {'kind': 'object', 'fields': _parse_fields(text[1:-1])}
    if text in SCALARS:
        return {'kind': 'scalar', 'name': text}
    return None


def _parse_fields(body):
    """`k: T, k2: T2` → {k: AST}（只在 depth==0 的逗号处切）。"""
    fields, depth, start = {}, 0, 0
    pieces = []
    for index, ch in enumerate(body):
        if ch in '<{(':
            depth += 1
        elif ch in '>})':
            depth -= 1
        elif ch == ',' and depth == 0:
            pieces.append(body[start:index])
            start = index + 1
    pieces.append(body[start:])
    for piece in pieces:
        if ':' not in piece:
            continue
        name, _, spec = piece.partition(':')
        fields[name.strip()] = parse(spec)
    return fields


def _check(ast, value, path, errors):
    if ast is None:
        return
    kind = ast['kind']
    if kind == 'union':
        for option in ast['options']:
            if not _check(option, value, path, []):
                return
        errors.append(f'{path}: 不匹配任何可选类型')
        return
    if kind == 'scalar':
        if not SCALARS[ast['name']](value):
            errors.append(f'{path}: 期望 {ast["name"]}，实际 {type(value).__name__}')
        return
    if kind == 'enum':
        if value not in ast['members']:
            errors.append(f'{path}: {value!r} 不在 enum 里')
        return
    if kind == 'array':
        if not isinstance(value, list):
            errors.append(f'{path}: 期望 array，实际 {type(value).__name__}')
            return
        for index, item in enumerate(value):
            _check(ast['item'], item, f'{path}[{index}]', errors)
        return
    if kind == 'object':
        if not isinstance(value, dict):
            errors.append(f'{path}: 期望 object，实际 {type(value).__name__}')
            return
        for name, sub in ast['fields'].items():
            if name in value:
                _check(sub, value[name], f'{path}.{name}', errors)
        return


def payload_type_errors(kind, payload, specs):
    """按合同里该 kind 的类型串校验一个 payload → 错误描述列表。"""
    ast = parse(specs.get(kind) or '')
    if ast is None:
        return [f'{kind}: 合同类型串无法解析']
    errors = []
    _check(ast, payload, kind, errors)
    return errors


def payload_types(contract_path):
    """读合同 → {kind: 原始类型串}。"""
    data = json.loads(open(contract_path, encoding='utf-8').read())
    return dict(data.get('payload_types') or {})
