"""Scan every stored card ID and every effect row with the frozen parser."""
import contextlib
import dataclasses
import math
import multiprocessing
import sys
import time
import traceback
import warnings
from .common import dumps, encode, gz_out, ro, write_json

_DB = None


def init_worker(inputs):
    global _DB
    sys.path.insert(0, str(inputs / 'scorer'))
    from database.card_db import CardDatabase
    from database.card_db._string_table import StringTable
    # Preserve the frozen builder/loader; only replace connection creation with mode=ro.
    _DB = CardDatabase.__new__(CardDatabase)
    _DB.conn = ro(inputs / 'cards.cdb')
    _DB.string_table = StringTable(str(inputs / 'strings.conf'))
    _DB._cache = {}


def parse_one(cid):
    from parser.text_parser import segment_card
    result = {'card_id': cid, 'atoms': [], 'rows': [], 'warnings': [], 'error': None}
    try:
        # Bypass alias resolution/caching; each datas.id supplies its own text.
        card = _DB._load_card(cid)
        if card is None:
            raise ValueError('Card loader returned None')
        result['card_name'] = card.cname
        result['raw_text'] = card.cdesc or ''
        result['raw_pendulum'] = card.cpend or ''
        with warnings.catch_warnings(record=True) as found:
            warnings.simplefilter('always')
            card = segment_card(card)
        result['warnings'] = [f'{w.category.__name__}: {w.message}' for w in found]
        if len(card.ceffects) != 3:
            raise ValueError(f'Expected 3 rows; got {len(card.ceffects)}')
        for row, atoms in enumerate(card.ceffects):
            result['rows'].append({'row': row, 'instances': len(atoms),
                                   'groups': len({a.effect_id for a in atoms})})
            for ordinal, atom in enumerate(atoms):
                fields = {k: encode(v) for k, v in vars(atom).items()}
                base = fields['base_value']
                if not isinstance(base, (int, float)) or not math.isfinite(base):
                    raise ValueError(f'Nonfinite/non-numeric base_value: row={row}, ordinal={ordinal}')
                result['atoms'].append({'card_id': cid, 'row': row, 'ordinal': ordinal,
                                        'effect_id': atom.effect_id, 'seq': atom.seq,
                                        'type': atom.type, 'is_meta': atom.is_meta,
                                        'fields': fields})
    except Exception:
        result['error'] = traceback.format_exc()
        result['atoms'] = []  # A failed card is never presented as a successful partial parse.
    return result


def scan(out, workers, limit=None):
    import json
    import os
    expected_env = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))['environment']
    for key, value in expected_env.items():
        if os.environ.get(key) != value:
            raise RuntimeError(f'Frozen parser environment changed: {key}')
    inputs = out / 'inputs'
    conn = ro(inputs / 'cards.cdb')
    ids = [r[0] for r in conn.execute('SELECT id FROM datas ORDER BY id')]
    conn.close()
    if limit is not None:
        ids = ids[:limit]
    if not ids:
        raise ValueError('Empty card pool')
    start = time.perf_counter()
    stats = {'cards': len(ids), 'parsed_cards': 0, 'error_cards': 0, 'warning_cards': 0,
             'instances': 0, 'empty_cards': 0, 'rows': {str(i): 0 for i in range(3)},
             'deduplication': 'none; identity=(stored card_id,row,ordinal); repeated effects retained',
             'loader': 'frozen CardDatabase._load_card(stored_id), no alias remapping',
             'workers': workers, 'full_pool': limit is None}
    with contextlib.ExitStack() as stack:
        raw = stack.enter_context(gz_out(out / 'raw-text.jsonl.gz'))
        atoms = stack.enter_context(gz_out(out / 'instances.jsonl.gz'))
        errors = stack.enter_context(open(out / 'parse-errors.jsonl', 'w', encoding='utf-8'))
        diagnostics = stack.enter_context(gz_out(out / 'card-results.jsonl.gz'))
        pool = stack.enter_context(multiprocessing.Pool(workers, initializer=init_worker, initargs=(inputs,)))
        for n, result in enumerate(pool.imap(parse_one, ids, chunksize=16), 1):
            if 'raw_text' in result:
                raw.write(dumps({k: result[k] for k in ['card_id', 'card_name', 'raw_text', 'raw_pendulum']}) + '\n')
            if result['error']:
                stats['error_cards'] += 1
                errors.write(dumps({'card_id': result['card_id'], 'error': result['error']}) + '\n')
            else:
                stats['parsed_cards'] += 1
                stats['empty_cards'] += not result['atoms']
            stats['warning_cards'] += bool(result['warnings'])
            for atom in result.pop('atoms'):
                stats['instances'] += 1
                stats['rows'][str(atom['row'])] += 1
                atoms.write(dumps(atom) + '\n')
            result.pop('raw_text', None)
            result.pop('raw_pendulum', None)
            diagnostics.write(dumps(result) + '\n')
            if n % 1000 == 0 or n == len(ids):
                elapsed = time.perf_counter() - start
                print(f'text {n}/{len(ids)}; {stats["instances"]} atoms; '
                      f'{elapsed:.1f}s; ETA {(len(ids)-n)*elapsed/n:.1f}s', flush=True)
    stats['seconds'] = round(time.perf_counter() - start, 3)
    write_json(out / 'text-summary.json', stats)
    return stats
