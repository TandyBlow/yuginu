# -*- coding: utf-8 -*-
"""verify_closure_contract — 冻结字段合同闸（四个验收入口必经）。

覆盖：递归键序、记录字段/枚举/类型/表示分支、source/target 身份、deps
必要集与无环、root/domain 精确集合与状态、run 版本/请求/输入/counts/退出码。
"""
import json
import pathlib

from verify_closure_context import jsonl
from verify_closure_contract_cards import check_cards
from verify_closure_contract_records import check_records
from verify_closure_contract_run import check_run


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def _sorted_keys(obj):
    if isinstance(obj, dict):
        keys = list(obj)
        if keys != sorted(keys):
            return False
        return all(_sorted_keys(v) for v in obj.values())
    if isinstance(obj, list):
        return all(_sorted_keys(v) for v in obj)
    return True


def check_serialization(out):
    failures = []
    for name in ('closure_records.jsonl', 'closure_cards.jsonl'):
        text = (out / name).read_text(encoding='utf-8')
        lines = [x for x in text.splitlines() if x]
        for i, line in enumerate(lines):
            try:
                obj = json.loads(line)
            except ValueError:
                failures.append(f'{name}:bad_json@{i}')
                continue
            if canonical(obj) != line:
                failures.append(f'{name}:key_order@{i}')
        if text and not text.endswith('\n'):
            failures.append(f'{name}:missing_final_newline')
    try:
        run = json.loads((out / 'closure_run.json').read_text(
            encoding='utf-8'))
    except ValueError:
        return failures + ['closure_run.json:bad_json']
    if not _sorted_keys(run):
        failures.append('closure_run.json:key_order')
    return failures


def validate(out_dir):
    out = pathlib.Path(out_dir)
    failures = check_serialization(out)
    try:
        records = jsonl(out / 'closure_records.jsonl')
        cards = jsonl(out / 'closure_cards.jsonl')
        run = json.loads((out / 'closure_run.json').read_text(
            encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return failures + [f'artifact_unreadable:{type(exc).__name__}']
    failures.extend(check_records(records))
    failures.extend(check_cards(cards, records))
    failures.extend(check_run(run, records, cards))
    return failures
