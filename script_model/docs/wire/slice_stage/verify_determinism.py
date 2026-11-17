# -*- coding: utf-8 -*-
"""verify_determinism — 双跑逐字节一致（机器证据要求之一）。

同一输入、同一代码跑两次，产出的工件必须逐字节相同；否则「这条数字可复现」不成立。

用法（比较两个目录里同名文件）：

```
python -m slice_stage.verify_determinism <dir_a> <dir_b> --files instances.jsonl instance-ledger.json
```

不比较 `progress.json` 之类的运行状态（含时间戳）。
"""
import hashlib
import json
import sys
import pathlib

IGNORED = ('progress.json',)
DEFAULT_FILES = ('instances.jsonl', 'instance-ledger.json', 'scripts.jsonl',
                 'summary.json', 'render-coverage.json', 'per_script.jsonl',
                 'diffs.jsonl', 'coverage.jsonl')


def _sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def compare(dir_a, dir_b, files=None):
    """→ {file: {a, b, identical}}；缺文件记为 identical=False 并注明原因。"""
    first, second = pathlib.Path(dir_a), pathlib.Path(dir_b)
    wanted = files or DEFAULT_FILES
    out = {}
    for name in wanted:
        left, right = first / name, second / name
        if not left.exists() and not right.exists():
            continue
        if not left.exists() or not right.exists():
            out[name] = {'a': str(left), 'b': str(right), 'identical': False,
                         'reason': 'missing_on_one_side'}
            continue
        left_sha, right_sha = _sha(left), _sha(right)
        out[name] = {'a': left_sha, 'b': right_sha,
                     'identical': left_sha == right_sha}
    return out


def run(dir_a, dir_b, files=None):
    result = compare(dir_a, dir_b, files)
    differing = [name for name, row in result.items() if not row['identical']]
    payload = {'a': str(dir_a), 'b': str(dir_b), 'files': result,
               'identical': not differing, 'differing': differing,
               'ignored': list(IGNORED)}
    print(json.dumps({'identical': payload['identical'],
                      'files': {name: row.get('a') for name, row in
                                result.items()},
                      'differing': differing}, ensure_ascii=False))
    return payload


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print('usage: verify_determinism <dir_a> <dir_b> [--files a b c]')
        return 2
    files = None
    if '--files' in argv:
        cut = argv.index('--files')
        files = argv[cut + 1:]
        argv = argv[:cut]
    payload = run(argv[0], argv[1], files)
    return 0 if payload['identical'] else 1


if __name__ == '__main__':
    sys.exit(main())
