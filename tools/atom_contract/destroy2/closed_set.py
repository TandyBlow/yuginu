"""Mechanical closed-set derivation for the per-fact ownership review program.

Population, bound, skipped and residual are all derived from a run's own ledgers so
that "exhausted" is a checkable claim, not a stated one. The round verify asserts
bound ∪ skipped ⊆ population with no overlap and that the emitted residual artifact
matches the derivation byte-for-byte.
"""
import collections
import csv
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location

from ..common import sha
from .ownership import SKIPPED as LIVE_SKIPPED

REVIEWED_METHOD = 'manual_ownership_correspondence'


def load_frozen_ownership(out):
    """Archived scanner tables when present (stable re-runs after later rounds grow the live
    tables), else the live module (first verification of a brand-new run directory)."""
    assert_scanner_matches_previous_manifest(out, _recorded_sources(out))
    archived = out / 'scanner/tools/atom_contract/destroy2/ownership.py'
    if archived.is_file():
        pkg = 'tools.atom_contract.destroy2'
        # 归档依赖隔离：拆表后的归档 ownership 会 from .routes_45/.routes_67 导入——
        # 先把该轮 scanner 里的依赖模块以正式名插入 sys.modules 遮蔽活模块，exec 完毕
        # 按 saved 还原（复核者实测：否则活 routes 增长会改变冻结加载结果且归档哈希不变）
        saved, inserted = {}, {}
        for dep in ['routes_45', 'routes_67']:
            dep_file = archived.parent / (dep + '.py')
            if not dep_file.is_file():
                continue  # 单体归档（第五/六轮）无拆分依赖，直接执行归档本体
            name = pkg + '.' + dep
            saved[name] = sys.modules.get(name)
            dep_spec = spec_from_file_location(name, dep_file)
            dep_mod = module_from_spec(dep_spec)
            dep_mod.__package__ = pkg
            sys.modules[name] = dep_mod
            dep_spec.loader.exec_module(dep_mod)
            inserted[name] = dep_mod
        try:
            spec = spec_from_file_location(pkg + '._archived_ownership', archived)
            mod = module_from_spec(spec)
            mod.__package__ = pkg
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
        finally:
            for name in inserted:
                if saved[name] is None:
                    del sys.modules[name]
                else:
                    sys.modules[name] = saved[name]
        return mod.OWNERSHIP_ROUTES, mod.OWNERSHIP_ROUTE_META, mod.SKIPPED
    from .ownership import OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED
    return OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED


def read_csv(path):
    with open(path, encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def derive(bindings_path, differences_path, skipped=None):
    """Population = operation-path routes on both-cohort cards; split into bound/skipped/residual.

    skipped: 该轮冻结的跳过卡集合（verify 从归档 scanner 注入），缺省用活表。
    """
    bindings = read_csv(bindings_path)
    cohorts = {r['card_id']: r['raw_cohort'] for r in read_csv(differences_path)}
    op_routes = collections.Counter(r['card_id'] for r in bindings if r['schedule'] == 'operation_call_path')
    population, bound, skipped_rows = [], [], []
    for r in bindings:
        if r['schedule'] != 'operation_call_path' or cohorts.get(r['card_id']) != 'both':
            continue
        routes_per_card = op_routes[r['card_id']]
        group_count = min(len(json.loads(r['text_groups'])), 9)
        row = {'card_id': int(r['card_id']), 'fact_id': r['fact_id'], 'span': r['source_ref'].split('::')[1].split(':')[1],
               'routes_per_card': routes_per_card, 'candidate_groups': r['text_groups'],
               'binding_method': r['binding_method'], 'binding_status': r['binding_status']}
        population.append(row)
        if r['binding_method'] == REVIEWED_METHOD:
            bound.append(row)
        elif int(r['card_id']) in (LIVE_SKIPPED if skipped is None else skipped):
            skipped_rows.append(row)
    bound_keys = {(r['card_id'], r['fact_id']) for r in bound}
    skipped_keys = {(int(r['card_id']), r['fact_id']) for r in skipped_rows}
    assert not bound_keys & skipped_keys, bound_keys & skipped_keys
    reviewed_keys = bound_keys | skipped_keys
    residual = [r for r in population if (r['card_id'], r['fact_id']) not in reviewed_keys]
    shapes = collections.Counter((r['routes_per_card'], min(len(json.loads(r['candidate_groups'])), 9))
                                 for r in residual)
    return {'population': population, 'bound': bound, 'skipped': skipped_rows, 'residual': residual,
            'shapes': {f'{k[0]}route_{k[1]}group': v for k, v in sorted(shapes.items())}}


def group_mismatches(bound_rows, routes):
    """fact→文本组的组值断言：META 只锁 AST 路径，交换同 span 两条绑定的组值须在此拦下。

    bound_rows: {(card_id, fact_id): row}，row 需含 text_groups（JSON，如 "[[1,2]]"）。
    返回 [(key, ledger_text_groups)]，空列表即全一致。
    """
    bad = []
    for key, group in routes.items():
        row = bound_rows.get(key)
        if row is None:
            bad.append((key, 'unbound'))
        elif json.loads(row['text_groups']) != [list(group)]:
            bad.append((key, row['text_groups']))
    return bad


def write_residual(path, derivation):
    fields = ['card_id', 'fact_id', 'span', 'routes_per_card', 'candidate_groups', 'binding_method', 'binding_status']
    rows = sorted(derivation['residual'], key=lambda r: (r['card_id'], r['fact_id']))
    with open(path, 'w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def _recorded_sources(out):
    manifest_path = out / 'manifest.json'
    if not manifest_path.is_file():
        return []
    return json.loads(manifest_path.read_text(encoding='utf-8'))['runtime_and_audit_sources']


def archive_sources(out, entries):
    """Copy audit/runtime sources into out/scanner preserving existing frozen archives.

    entries: [(rel_posix, absolute_path)]。已存在的 scanner 文件一概不覆盖——复验不得把
    增长后的活表写回归档（复核者实测：覆盖后第二次复验必因缺新键而失败）。返回 manifest
    的 runtime_and_audit_sources 条目包含全部历史来源，即使活码已删除或移动。
    先检查历史归档，缺失或漂移时失败，不用活码补写已冻结的文件。
    """
    import shutil
    recorded = _recorded_sources(out)
    assert_scanner_matches_previous_manifest(out, recorded)
    sources = {entry['path']: dict(entry) for entry in recorded}
    for rel, path in entries:
        if rel in sources:
            continue
        destination = out / 'scanner' / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            shutil.copyfile(path, destination)
        sources[rel] = {'path': rel, 'sha256': sha(destination), 'archive': f'scanner/{rel}'}
    return list(sources.values())


def assert_scanner_matches_previous_manifest(out, sources):
    """逐项核对旧 manifest：归档字节与来源记录都必须保留，不受当前活码集合影响。"""
    current = {entry['path']: entry for entry in sources}
    drifted = []
    for entry in _recorded_sources(out):
        path = entry['path']
        archive = entry.get('archive', f'scanner/{path}')
        archived = out / archive
        proposed = current.get(path, {})
        if (not archived.is_file() or sha(archived) != entry['sha256']
                or proposed.get('sha256') != entry['sha256']
                or proposed.get('archive', archive) != archive):
            drifted.append(path)
    assert not drifted, drifted
