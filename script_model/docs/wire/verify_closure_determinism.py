# -*- coding: utf-8 -*-
"""verify_closure_determinism — 双跑逐字节 + 稳定投影（无环境字段）。

records/cards 全文件逐字节相等；run 按稳定投影比较：递归键序序列化后
删除 inputs.source_db；run 其余部分不得含时间戳/主机/绝对路径字段。
exit 0=成立。
"""
import json
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from script_model.wire.closure_run import run  # noqa: E402

FILES = ('closure_records.jsonl', 'closure_cards.jsonl')
FORBIDDEN = ('started_at', 'wall_seconds', 'host', 'timestamp', 'git_head')


def _run_into(root, tag):
    out = pathlib.Path(root) / tag
    code = run(str(out))
    return out, code


def _project(data):
    data = json.loads(json.dumps(data))
    data.get('inputs', {}).pop('source_db', None)
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def main():
    root = pathlib.Path(tempfile.mkdtemp(prefix='closure-det-',
                                         dir=str(HERE.parents[1] / '_out')))
    try:
        failures = []
        first, code_a = _run_into(root, 'a')
        second, code_b = _run_into(root, 'b')
        if code_a != code_b or code_a != 0:
            failures.append(f'exit_code {code_a}/{code_b}')
        for name in FILES:
            if (first / name).read_bytes() != (second / name).read_bytes():
                failures.append(f'byte_diff:{name}')
        run_a = json.loads((first / 'closure_run.json').read_text(
            encoding='utf-8'))
        run_b = json.loads((second / 'closure_run.json').read_text(
            encoding='utf-8'))
        if _project(run_a) != _project(run_b):
            failures.append('projection_diff:closure_run.json')
        blob = json.dumps(run_a, ensure_ascii=False)
        for word in FORBIDDEN:
            if f'"{word}"' in blob:
                failures.append(f'env_field:{word}')
        if run_a['inputs'].get('source_db', {}).get('role') != \
                'provenance-only':
            failures.append('source_db_role')
        print(f'determinism: exit={code_a} byte_files={len(FILES)} '
              f'failures={failures or "none"}')
        return 1 if failures else 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
