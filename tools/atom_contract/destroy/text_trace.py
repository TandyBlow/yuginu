"""Observe frozen parser inputs without changing any parser rule; hash every replay."""
import collections
import hashlib
import multiprocessing
import sys
import traceback
import warnings
from ..common import dumps, encode, gz_out, read_lines, write_json
from ..text import init_worker

_CONTEXT = None
_REMOVAL = None


def init(inputs):
    init_worker(inputs)
    from parser.text_parser import _core
    from parser.atom_extractor import _atoms_ei
    from parser.atom_extractor import _core as atom_core
    global _CONTEXT, _REMOVAL
    _CONTEXT, _REMOVAL = [], []
    original_segment = _core.atomize_effect
    original_removal = _atoms_ei._extract_removal
    original_bare = atom_core._extract_bare_atoms

    def capture_segment(*args, **kwargs):
        value = original_segment(*args, **kwargs)
        _CONTEXT.append(value[1])
        return value

    def capture_removal(atoms, text, is_negate, card, condition_text=''):
        before = len(atoms)
        value = original_removal(atoms, text, is_negate, card, condition_text)
        for atom in atoms[before:]:
            if atom.type in ['DESTROY', 'DESTROY_MASS']:
                _REMOVAL.append((atom, text, condition_text, '_removal.py'))
        return value

    def capture_bare(atoms, text, card, condition_text=''):
        before = len(atoms)
        value = original_bare(atoms, text, card, condition_text)
        for atom in atoms[before:]:
            if atom.type in ['DESTROY', 'DESTROY_MASS']:
                _REMOVAL.append((atom, text, condition_text, '_bare_atoms.py'))
        return value

    _core.atomize_effect = capture_segment
    _atoms_ei._extract_removal = capture_removal
    atom_core._extract_bare_atoms = capture_bare


def trace_one(task):
    from .. import text as text_module
    from parser.text_parser import segment_card
    cid, expected = task
    _CONTEXT.clear()
    _REMOVAL.clear()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            card = segment_card(text_module._DB._load_card(cid))
        digest = hashlib.sha256()
        origins = {id(a): (text, cond, source) for a, text, cond, source in _REMOVAL}
        texts, atoms = [], []
        for row, effects in enumerate(_CONTEXT, 1):
            for effect in effects:
                texts.append({'row': row, 'effect_id': effect.id,
                    **{k: encode(getattr(effect, k, None)) for k in
                       ['effect_text', 'condition_text', 'cost_text', 'optional_effect_text']},
                    'action_types': [a.type for a in effect.atoms]})
        for row, aa in enumerate(card.ceffects):
            for ordinal, a in enumerate(aa):
                atom = {'card_id': cid, 'row': row, 'ordinal': ordinal,
                        'effect_id': a.effect_id, 'seq': a.seq, 'type': a.type,
                        'is_meta': a.is_meta, 'fields': {k: encode(v) for k, v in vars(a).items()}}
                digest.update((dumps(atom) + '\n').encode('utf-8'))
                if a.type in ['DESTROY', 'DESTROY_MASS']:
                    text, cond, source = origins.get(id(a), ('', '', ''))
                    atoms.append({'row': row, 'ordinal': ordinal, 'effect_id': a.effect_id,
                                  'type': a.type, 'removal_input': text, 'condition_input': cond,
                                  'producer': 'scorer/parser/atom_extractor/' + source if source else 'unresolved'})
        actual = digest.hexdigest()
        return {'card_id': cid, 'hash_matches': actual == expected, 'expected': expected,
                'actual': actual, 'effects': texts, 'atoms': atoms, 'error': ''}
    except Exception:
        return {'card_id': cid, 'hash_matches': False, 'error': traceback.format_exc()}


def trace(base, out, workers, extra=False):
    tasks = [(r['card_id'], r['instance_sha256']) for r in read_lines(out / 'cards.jsonl.gz')]
    if extra:
        selected = {r['card_id'] for r in read_lines(out / 'text-traces.jsonl.gz')
                    if any(a['producer'] == 'unresolved' for a in r.get('atoms', []))}
        tasks = [t for t in tasks if t[0] in selected]
    summary = collections.Counter()
    with gz_out(out / ('text-traces-extra.jsonl.gz' if extra else 'text-traces.jsonl.gz')) as target:
        with multiprocessing.Pool(workers, initializer=init, initargs=(base / 'inputs',)) as pool:
            for n, record in enumerate(pool.imap(trace_one, tasks, chunksize=8), 1):
                target.write(dumps(record) + '\n')
                summary['cards'] += 1
                summary['hash_matches'] += record['hash_matches']
                summary['errors'] += bool(record['error'])
                if n % 500 == 0 or n == len(tasks):
                    print(f'text context replay {n}/{len(tasks)}; matches={summary["hash_matches"]}', flush=True)
    result = dict(summary)
    write_json(out / ('text-trace-extra-summary.json' if extra else 'text-trace-summary.json'), result)
    if result.get('errors') or result['hash_matches'] != len(tasks):
        raise ValueError('Frozen parser replay differs; semantic audit must stop')
    return result
