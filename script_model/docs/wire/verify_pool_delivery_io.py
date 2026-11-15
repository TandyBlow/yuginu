# -*- coding: utf-8 -*-
"""verify_pool_delivery_io — 交付核验用的只读输入（零生产导入）。"""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]          # script_model
LEDGER_DIR = ROOT / '_out/completeness_final'
UBIQUITY = 'script/utility.lua'


def resolve_ledger(directory=None):
    directory = pathlib.Path(directory or LEDGER_DIR)
    manifest = json.loads((directory / 'artifact_manifest.json')
                          .read_text('utf-8'))
    path = directory / 'node_ledger.jsonl'
    if not path.exists():
        raise SystemExit('ledger_artifact_missing')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if not manifest.get('node_ledger.jsonl') or \
            digest != manifest['node_ledger.jsonl']:
        raise SystemExit('ledger_artifact_missing')
    return path


def payload_keys(spec):
    """合同 payload 类型串的顶层键名集合（只看最外层 {} 内 depth==1）。"""
    names, depth, token = set(), 0, ''
    for ch in spec:
        if ch == '{':
            depth += 1
            token = ''
        elif ch == '}':
            depth -= 1
            token = ''
            if depth == 0 and names:
                break
        elif depth == 1 and ch == ':':
            head = token.strip()
            if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', head or ''):
                names.add(head)
            token = ''
        elif depth == 1 and (ch.isalnum() or ch == '_'):
            token += ch
        else:
            token = ''
    return names


def ledger_groups(path):
    """总账逐脚本分组（总账按 path 排序，内存只驻留一个脚本）。"""
    current, rows = None, []
    with open(path, encoding='utf-8') as stream:
        for line in stream:
            head = line[:100]
            script = head.split('"path": "', 1)[1].split('"', 1)[0]
            if script != current:
                if current is not None:
                    yield current, rows
                current, rows = script, []
            rows.append(json.loads(line))
    if current is not None:
        yield current, rows


def omega_of(rows):
    """开放实例索引：id → (ptr, source_sha256, obligation)。"""
    index = {}
    for row in rows:
        for inst in row.get('translation', []):
            if inst.get('status') in ('gap', 'unproven'):
                index[inst['id']] = (row['ptr'], row['source_sha256'],
                                     inst['obligation'])
    return index
