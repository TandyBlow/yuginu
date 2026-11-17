# -*- coding: utf-8 -*-
"""correspondence_data — 切片 S 的只读取数：源码、账本行、交付记录、合同终点。

三条纪律：
1. 账本只作枚举/坐标（`A-1`）：流式读、按 path 过滤、记整文件 sha256；
2. 交付记录按 `id` 与 `evidence.source_ptr` 取，不用其状态字段推结论；
3. 不导入生产模块（`script_model.wire`），合同只读 `primitive_contract.json`。
"""
import hashlib
import json
import pathlib
import re
import re
import zipfile

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')


def zip_sources(zip_path, paths):
    """冻结 zip → {path: {src, sha256}}；sha 按字节自算。"""
    out = {}
    with zipfile.ZipFile(zip_path) as archive:
        for path in paths:
            raw = archive.read(path)
            out[path] = {'src': raw.decode('utf-8', errors='replace'),
                         'sha256': hashlib.sha256(raw).hexdigest()}
        constants = archive.read('script/constant.lua').decode(
            'utf-8', errors='replace')
    return out, constants


def ledger_rows(ledger_path, paths, progress=None):
    """流式读冻结账本 → ({path: [row]}, 文件身份)。整文件 sha256 随读取累计。"""
    selected = set(paths)
    digest = hashlib.sha256()
    index, total = {}, 0
    with open(ledger_path, 'rb') as stream:
        for raw in stream:
            digest.update(raw)
            total += 1
            match = _PATH_RE.search(raw)
            if match is None:
                continue
            path = match.group(1).decode('utf-8')
            if path in selected:
                index.setdefault(path, []).append(json.loads(raw.decode('utf-8')))
            if progress and total % 200000 == 0:
                progress(f'ledger {total} lines')
    return index, {'sha256': digest.hexdigest(), 'lines': total,
                   'selected_rows': sum(len(rows) for rows in index.values())}


def delivery_records(delivery_dir, paths):
    """交付目录 → {path: [record]}；按文件名 `<脚本名>.jsonl` 取。"""
    root = pathlib.Path(delivery_dir) / 'records'
    out = {}
    for path in paths:
        target = root / (path.split('/')[-1] + '.jsonl')
        if not target.exists():
            out[path] = []
            continue
        with target.open(encoding='utf-8') as stream:
            out[path] = [json.loads(line) for line in stream if line.strip()]
    return out


def contract_endpoints(contract_path):
    """冻结合同 → {冒号方法名: primitive_id}；多值或缺失的方法不入表。"""
    data = json.loads(pathlib.Path(contract_path).read_text(encoding='utf-8'))
    found = {}
    for entry in data.get('engine_endpoints') or []:
        sig = entry.get('sig') or ''
        if ':' not in sig:
            continue
        method = sig.split(':', 1)[1].split('(', 1)[0]
        if method in found and found[method] != entry['id']:
            found[method] = None
        else:
            found[method] = entry['id']
    return {name: value for name, value in found.items() if value}


def contract_all_endpoints(contract_path, aliases=None):
    """冻结合同 → {'colon'|'dot'|'bare': {源码写法: 目标条目}}。

    库函数域的名字按库源码里的别名解析（如 `utility.lua` 的 `aux=Auxiliary`），
    解析后的名字就是交付记录里 `target.domain_id` 的预期值。
    """
    data = json.loads(pathlib.Path(contract_path).read_text(encoding='utf-8'))
    aliases = aliases or {}
    maps = {'colon': {}, 'dot': {}, 'bare': {}}
    entries = list(data.get('engine_endpoints') or []) + \
        list(data.get('lib_domain_functions') or []) + \
        list(data.get('lua_std_primitives') or [])
    for entry in entries:
        head = (entry.get('sig') or '').split('(', 1)[0]
        if not re.match(r'^[A-Za-z_]\w*(?:[:.][A-Za-z_]\w*)*$', head):
            continue
        item = {'id': entry['id'], 'kind': entry.get('kind'),
                'domain_id': None}
        if item['kind'] == 'lib_function' and '.' in head:
            prefix, rest = head.split('.', 1)
            item['domain_id'] = f"{aliases.get(prefix, prefix)}.{rest}"
            maps['dot'][item['domain_id']] = item
        if ':' in head:
            maps['colon'][head.split(':', 1)[1]] = item
        elif '.' in head:
            maps['dot'][head] = item
        elif head:
            maps['bare'][head] = item
    return maps


def script_paths(zip_path, limit=None):
    """冻结 zip 的卡片脚本路径，按字典序；limit 为切片上界（不是抽样）。"""
    with zipfile.ZipFile(zip_path) as archive:
        names = sorted(name for name in archive.namelist()
                       if name.startswith('script/c') and name.endswith('.lua'))
    return names[:limit] if limit else names
