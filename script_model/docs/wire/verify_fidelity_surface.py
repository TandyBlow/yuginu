# -*- coding: utf-8 -*-
"""verify_fidelity_surface — 冻结保真检查器的全池通过/拒收面独立重算。

要点（这是本轮的核心测量，不是抽样）：
- 对 13,224 个脚本逐个跑冻结检查器 `closure_fidelity_v2.report`；
- 拒收时按「首个失败面」归因，类别固定为：
  layout_local / layout_other / unsupported_stmt:<kind> / order_mismatch /
  v2_unsupported:<detail> / function_missing / lua_parse_none / params /
  body_diff；
- 另跑一个**仅用于归因**的对照：两侧数值字面量按数值相等后，body_diff 是否
  消失。对照不改变冻结判据，只回答「有多少拒收只是写法不同」。

与 `fidelity-surface-v1.json` 逐字段比对，exit 0=清单成立。
"""
import argparse
import collections
import hashlib
import json
import multiprocessing as mp
import pathlib
import sqlite3
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DB = ROOT / '_out/v2.sqlite3'
ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')
ARTIFACT = HERE / 'fidelity-surface-v1.json'
LIBS = {'script/constant.lua', 'script/procedure.lua', 'script/utility.lua'}
sys.path.insert(0, str(ROOT.parent))

from script_model.wire import (closure_fidelity,  # noqa: E402
                               closure_fidelity_v2)


def sha_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def canon_num(text):
    text = str(text).strip()
    try:
        if text.lower().startswith(('0x', '-0x')):
            return ('int', (-1 if text.startswith('-') else 1)
                    * int(text.lstrip('-'), 16))
        if any(c in text for c in '.eE'):
            return ('float', float(text))
        return ('int', int(text))
    except ValueError:
        return ('raw', text)


def normalize(node):
    if isinstance(node, list):
        if len(node) == 2 and node[0] == 'num':
            return ['num', canon_num(node[1])]
        return [normalize(item) for item in node]
    return node


def classify(src, doc, scope):
    strict = doc.get('card_id') is not None
    try:
        order, spans = closure_fidelity.script_layout(src, strict)
    except (ValueError, IndexError) as exc:
        text = str(exc)
        return f'layout_local' if "'kw', 'local'" in text else 'layout_other'
    if strict and set(order) != set(scope):
        return 'order_mismatch'
    lua, v2 = {}, {}
    for name in scope:
        lua[name] = (closure_fidelity.parse_definition(spans[name], name)
                     if name in spans else None)
        fndef = (doc.get('functions') or {}).get(name)
        if fndef is None:
            return 'function_missing'
        try:
            v2[name] = closure_fidelity_v2.v2_function(fndef)
        except (KeyError, ValueError) as exc:
            parts = str(exc).split()
            detail = ':'.join(parts[1:2] + parts[2:3]) if len(parts) > 1                 else type(exc).__name__
            return f'v2_unsupported:{detail}'
    if any(lua[name] is None for name in scope):
        return 'lua_parse_none'
    if any(lua[n]['params'] != v2[n]['params']
           or lua[n]['varargs'] != v2[n]['varargs'] for n in scope):
        return 'params'
    if all(lua[n]['body'] == v2[n]['body'] for n in scope):
        return 'ok'
    if all(normalize(lua[n]['body']) == normalize(v2[n]['body'])
           for n in scope):
        return 'body_diff_numeric_only'
    return 'body_diff'


def one(path):
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    row = con.execute('select json from v2_script where path=?',
                      (path,)).fetchone()
    con.close()
    doc = json.loads(row[0])
    scope = sorted(doc.get('functions') or {})
    src = zipfile.ZipFile(ZIP).read(path).decode('utf-8')
    return path, classify(src, doc, scope)


def build(jobs):
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    paths = sorted(r[0] for r in con.execute('select path from v2_script'))
    with mp.Pool(jobs) as pool:
        results = pool.map(one, paths, chunksize=32)
    tally = collections.Counter(reason for _path, reason in results)
    classes = {reason: [p for p, r in results if r == reason]
               for reason in tally}
    out = {'schema': 'fidelity-surface-v1', 'scripts': len(paths),
           'inputs': {'v2_sha256': sha_file(DB), 'lua_zip_sha256': sha_file(ZIP)},
           'tally': dict(sorted(tally.items())),
           'accepted_sha256': hashlib.sha256('\n'.join(
               sorted(classes.get('ok', []))).encode('utf-8')).hexdigest(),
           'by_class_sha256': {reason: hashlib.sha256('\n'.join(sorted(
               classes[reason])).encode('utf-8')).hexdigest()
               for reason in sorted(classes)}}
    cards = collections.Counter()
    for reason in tally:
        for path in classes[reason]:
            cards[reason] += 0 if path in LIBS else 1
    out['card_tally'] = {k: cards[k] for k in sorted(cards)}
    return out


def compare(want, got, path=''):
    if isinstance(want, dict) and isinstance(got, dict):
        out = [f'{path}: keys'] if set(want) != set(got) else []
        for key in sorted(set(want) & set(got)):
            out.extend(compare(want[key], got[key], f'{path}/{key}'))
        return out
    return [] if want == got else [f'{path}: {want!r} != {got!r}']


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--jobs', type=int, default=8)
    args = parser.parse_args(argv)
    fresh = build(args.jobs)
    if args.write:
        ARTIFACT.write_text(json.dumps(fresh, ensure_ascii=False,
                                       sort_keys=True, indent=1) + '\n',
                            encoding='utf-8', newline='\n')
        print('wrote', ARTIFACT.name)
        return 0
    want = json.loads(ARTIFACT.read_text(encoding='utf-8'))
    failures = compare(want, fresh)
    print(f'fidelity-surface: scripts={fresh["scripts"]} '
          f'tally={fresh["tally"]}')
    print(f'failures={failures[:3] or "none"} count={len(failures)}')
    return 1 if failures else 0


if __name__ == '__main__':
    mp.freeze_support()
    sys.exit(main())
