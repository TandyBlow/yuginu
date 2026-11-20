"""Freeze actual dirty code and data, without changing the worktree or Git index."""
import datetime
import importlib.metadata
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import zipfile
from .common import csv_out, ro, sha, write_json


def git(root, *args):
    return subprocess.check_output(['git', '-c', f'safe.directory={root.as_posix()}',
                                    *args], cwd=root)


def freeze(root, out, script_zip):
    out.mkdir(parents=True, exist_ok=False)
    frozen = out / 'inputs'
    frozen.mkdir()
    status = git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all')
    dirty = []
    parts = iter(status.decode('utf-8').split('\0'))
    for part in parts:
        if not part:
            continue
        state, name = part[:2], part[3:]
        old = next(parts) if 'R' in state or 'C' in state else ''
        p = root / name
        dirty.append({'status': state, 'path': name, 'old_path': old,
                      'sha256': sha(p) if p.is_file() else '',
                      'bytes': p.stat().st_size if p.is_file() else 0})
    csv_out(out / 'dirty-files.csv', dirty, ['status', 'path', 'old_path', 'sha256', 'bytes'])
    (out / 'tracked-worktree.patch').write_bytes(git(root, 'diff', '--binary', 'HEAD'))
    (out / 'index.patch').write_bytes(git(root, 'diff', '--cached', '--binary'))
    sources = sorted((root / 'scorer').rglob('*.py'))
    sources += [root / 'cards.cdb', root / 'scorer/cards.cdb', root / 'strings.conf',
                root / 'script_model/_out/v2.sqlite3']
    code = []
    for source in sources:
        rel = source.relative_to(root)
        dest = frozen / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        before = sha(source)
        shutil.copyfile(source, dest)
        if sha(dest) != before or sha(source) != before:
            raise RuntimeError(f'Input changed during freeze: {rel}')
        code.append({'path': rel.as_posix(), 'sha256': before, 'bytes': dest.stat().st_size})
    shutil.copyfile(script_zip, frozen / 'script.zip')
    zip_sha = sha(frozen / 'script.zip')
    if zip_sha != sha(script_zip):
        raise RuntimeError('Source ZIP changed during freeze')
    code.append({'path': 'script.zip', 'sha256': zip_sha,
                 'bytes': (frozen / 'script.zip').stat().st_size})
    conn = ro(frozen / 'script_model/_out/v2.sqlite3')
    meta = dict(conn.execute('SELECT key,value FROM meta'))
    if meta.get('build_complete') != '1' or meta.get('build_zip_hash') != zip_sha:
        raise RuntimeError('V2 incomplete or ZIP mismatch')
    rows = list(conn.execute('SELECT path,kind,sha256,json,error FROM v2_script ORDER BY path'))
    libs, failures = [], []
    with zipfile.ZipFile(frozen / 'script.zip') as z:
        expected = {n for n in z.namelist() if n.endswith('.lua')}
        if expected != {r[0] for r in rows}:
            raise RuntimeError('V2/source ZIP file set mismatch')
        import hashlib
        for path, kind, digest, payload, error in rows:
            if hashlib.sha256(z.read(path)).hexdigest() != digest:
                raise RuntimeError(f'V2/source content mismatch: {path}')
            if error or not payload:
                failures.append({'path': path, 'error': error or 'missing JSON'})
            if kind == 'lib':
                libs.append({'path': path, 'sha256': digest})
    conn.close()
    csv_out(out / 'frozen-files.csv', code, ['path', 'sha256', 'bytes'])
    deps = sorted(({'name': d.metadata['Name'], 'version': d.version}
                   for d in importlib.metadata.distributions()), key=lambda d: d['name'].lower())
    manifest = {'schema': 1, 'status': 'frozen', 'root': str(root), 'run_dir': str(out),
                'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                'head': git(root, 'rev-parse', 'HEAD').decode().strip(), 'dirty_files': len(dirty),
                'python': sys.version, 'python_executable': sys.executable,
                'platform': platform.platform(), 'dependencies': deps,
                'environment': {k: os.environ.get(k) for k in ['SKIP_DECL_FILTER', 'PYTHONHASHSEED']},
                'command': subprocess.list2cmdline([sys.executable, '-m', 'tools.atom_contract', *sys.argv[1:]]),
                'official_text_input': 'inputs/cards.cdb',
                'alternate_text_input': 'inputs/scorer/cards.cdb',
                'v2_meta': meta, 'libraries': libs, 'v2_errors': failures,
                'script_zip_source': str(script_zip), 'script_zip_sha256': zip_sha,
                'frozen_file_list': 'frozen-files.csv', 'dirty_file_list': 'dirty-files.csv'}
    write_json(out / 'manifest.json', manifest)
    return manifest


def check_frozen(out):
    import csv
    with open(out / 'frozen-files.csv', encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            if sha(out / 'inputs' / row['path']) != row['sha256']:
                raise RuntimeError(f'Frozen input changed: {row["path"]}')
