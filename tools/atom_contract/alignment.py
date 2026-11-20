"""Card-ID alignment; aliases and duplicate names remain visible, never merged."""
import collections
import re
from .common import csv_out, ro, dumps


def align(out):
    conn = ro(out / 'inputs/cards.cdb')
    cards = {cid: {'card_id': cid, 'name': name or '', 'alias': alias or 0,
                   'missing_text_record': missing, 'has_description': bool(desc)}
             for cid, alias, name, desc, missing in conn.execute(
                 'SELECT d.id,d.alias,t.name,t.desc,t.id IS NULL FROM datas d LEFT JOIN texts t ON t.id=d.id')}
    orphan_texts = list(conn.execute('SELECT id FROM texts WHERE id NOT IN (SELECT id FROM datas)'))
    conn.close()
    v2 = ro(out / 'inputs/script_model/_out/v2.sqlite3')
    scripts = {int(re.fullmatch(r'script/c(\d+)\.lua', p)[1]): (p, status, error)
               for p, status, error in v2.execute("SELECT path,status,error FROM v2_script WHERE kind='card'")}
    v2.close()
    names = collections.Counter(c['name'] for c in cards.values())
    rows = []
    for cid in sorted(cards.keys() | scripts.keys()):
        row = dict(cards.get(cid, {'card_id': cid, 'name': '', 'alias': 0,
                                   'missing_text_record': '', 'has_description': False}))
        alias = row['alias']
        candidates = [(i, *scripts[i]) for i in (cid, alias) if i and i in scripts]
        row.update(in_text=cid in cards, in_script=cid in scripts,
                   script_path=scripts.get(cid, ('', '', ''))[0],
                   alias_script_path=scripts.get(alias, ('', '', ''))[0],
                   alias_target_missing=bool(alias and alias not in cards),
                   name_conflict=bool(row['name'] and names[row['name']] > 1),
                   status='both' if cid in cards and cid in scripts else
                          'text_only' if cid in cards else 'script_only',
                   candidate_paths=dumps(sorted({c[1] for c in candidates})))
        rows.append(row)
    csv_out(out / 'card-alignment.csv', rows, list(rows[0]))
    counts = dict(collections.Counter(r['status'] for r in rows))
    counts.update(text_cards=len(cards), script_cards=len(scripts),
                  alias_rows=sum(bool(c['alias']) for c in cards.values()),
                  missing_text_records=sum(c['missing_text_record'] for c in cards.values()),
                  orphan_text_records=[r[0] for r in orphan_texts],
                  name_conflict_ids=sum(r['name_conflict'] for r in rows),
                  alias_target_missing=sum(r['alias_target_missing'] for r in rows))
    compare_cdb(out)
    return counts


def compare_cdb(out):
    a, b = (ro(out / 'inputs' / p) for p in ['cards.cdb', 'scorer/cards.cdb'])
    rows = []
    for table in ['datas', 'texts']:
        left = {r[0]: r for r in a.execute(f'SELECT * FROM {table}')}
        right = {r[0]: r for r in b.execute(f'SELECT * FROM {table}')}
        cols = [r[1] for r in a.execute(f'PRAGMA table_info({table})')]
        for cid in sorted(left.keys() | right.keys()):
            x, y = left.get(cid), right.get(cid)
            if x != y:
                changed = cols if x is None or y is None else [c for c, p, q in zip(cols, x, y) if p != q]
                rows.append({'table': table, 'card_id': cid, 'changed_fields': dumps(changed),
                             'official': dumps(x), 'alternate': dumps(y)})
    csv_out(out / 'cdb-differences.csv', rows,
            ['table', 'card_id', 'changed_fields', 'official', 'alternate'])
    a.close()
    b.close()
