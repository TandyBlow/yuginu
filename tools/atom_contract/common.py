"""Deterministic artifact encoding and read-only input helpers."""
import csv
import contextlib
import dataclasses
import enum
import gzip
import hashlib
import io
import json
import pathlib
import sqlite3


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def encode(value):
    if isinstance(value, enum.Enum):
        return {'enum': type(value).__name__, 'name': value.name}
    if dataclasses.is_dataclass(value):
        return {'dataclass': type(value).__name__, **{
            f.name: encode(getattr(value, f.name)) for f in dataclasses.fields(value)}}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in sorted(value.items(), key=lambda x: str(x[0]))}
    if isinstance(value, (set, frozenset)):
        return sorted((encode(v) for v in value), key=dumps)
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f'Unsupported payload: {type(value).__module__}.{type(value).__name__}')


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def write_json(path, value):
    pathlib.Path(path).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                           indent=2, allow_nan=False) + '\n', encoding='utf-8')


def csv_out(path, rows, columns):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='raise', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


@contextlib.contextmanager
def gz_out(path):
    with open(path, 'wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', mtime=0, fileobj=raw) as compressed:
            with io.TextIOWrapper(compressed, encoding='utf-8', newline='\n') as stream:
                yield stream


def read_lines(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        for line in f:
            yield json.loads(line)


def ro(path):
    conn = sqlite3.connect(pathlib.Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    conn.execute('PRAGMA query_only=ON')
    return conn
