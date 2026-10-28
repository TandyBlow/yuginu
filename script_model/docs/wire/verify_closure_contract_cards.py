# -*- coding: utf-8 -*-
"""verify_closure_contract_cards — root/domain 行精确集合、状态与 base 对账。"""
from verify_closure_context import REQUEST, contract
from verify_closure_contract_derive import derive, is_int
from verify_closure_contract_schema import REASON_CODES, STAGES

ROOT_KEYS = {'scope', 'path', 'instances_total', 'claimed', 'unclaimed',
             'base_verified', 'supported_domains', 'translation_status',
             'failures'}
DOMAIN_KEYS = {'scope', 'domain_id', 'identity', 'supports_roots',
               'instances_total', 'claimed', 'unclaimed',
               'translation_status', 'failures'}
BASE_KEYS = {'id', 'kind', 'basis_id', 'ledger_basis', 'atom', 'verdict'}
FAIL_KEYS = {'stage', 'key', 'reason_code'}
IDENT_KEYS = {'path', 'function', 'script_sha256'}
def check_cards(cards, records):
    expected_roots, expected_dom = derive(records)
    failures = []
    seen = set()
    roots = [c for c in cards if c.get('scope') == 'root']
    domains = [c for c in cards if c.get('scope') == 'domain']
    if len(roots) != len(REQUEST) or len(domains) != len(expected_dom):
        failures.append('card_row_count')
    for card in cards:
        if not isinstance(card, dict) or card.get('scope') not in (
                'root', 'domain'):
            failures.append('card_scope')
            continue
        key = ('root', card.get('path')) if card['scope'] == 'root' else (
            'domain', card.get('domain_id'))
        if key in seen:
            failures.append(f'duplicate_row@{key[1]}')
        seen.add(key)
        if card['scope'] == 'root':
            failures.extend(_root_failures(card, expected_roots))
        else:
            failures.extend(_domain_failures(card, expected_dom))
    if set(expected_roots) != {c.get('path') for c in roots}:
        failures.append('root_set')
    if set(expected_dom) != {c.get('domain_id') for c in domains}:
        failures.append('domain_set')
    return failures


def _base_failures(item):
    if not isinstance(item, dict) or set(item) != BASE_KEYS:
        return True
    if item.get('verdict') not in ('pass', 'fail'):
        return True
    if item.get('kind') == 'exemption':
        return item.get('atom') is not None or not item.get('basis_id') \
            or item.get('basis_id') not in contract()['exemptions']
    if item.get('kind') == 'atom_ref':
        return item.get('atom') is None or item.get('basis_id') is not None
    return True


def _root_failures(card, expected):
    out = []
    if set(card) != ROOT_KEYS:
        return [f'root_keys@{card.get("path")}']
    path = card.get('path')
    if path not in expected:
        return [f'root_unknown@{path}']
    want = expected[path]
    for field in ('instances_total', 'claimed', 'unclaimed'):
        if not is_int(card.get(field)) or card.get(field) != want[field]:
            out.append(f'root_count@{path}:{field}')
    if card.get('base_verified') != want['base_verified']:
        out.append(f'root_base@{path}')
    for item in card.get('base_verified') or []:
        if _base_failures(item):
            out.append(f'root_base_shape@{path}')
            break
    if card.get('supported_domains') != want['supported_domains']:
        out.append(f'root_supported@{path}')
    if card.get('failures') != want['failures']:
        out.append(f'root_failures@{path}')
    for fail in card.get('failures') or []:
        if not isinstance(fail, dict) or set(fail) != FAIL_KEYS or                 fail.get('stage') not in STAGES or                 fail.get('reason_code') not in REASON_CODES:
            out.append(f'root_failure_shape@{path}')
            break
    if card.get('translation_status') != want['translation_status']:
        out.append(f'root_status@{path}')
    return out


def _domain_failures(card, expected):
    out = []
    if set(card) != DOMAIN_KEYS:
        return [f'domain_keys@{card.get("domain_id")}']
    fn = card.get('domain_id')
    if fn not in expected:
        return [f'domain_unknown@{fn}']
    want = expected[fn]
    if set(card.get('identity') or {}) != IDENT_KEYS or \
            card.get('identity') != want['identity']:
        out.append(f'domain_identity@{fn}')
    for field in ('instances_total', 'claimed', 'unclaimed'):
        if not is_int(card.get(field)) or card.get(field) != want[field]:
            out.append(f'domain_count@{fn}:{field}')
    if card.get('supports_roots') != want['supports_roots']:
        out.append(f'domain_supports@{fn}')
    if card.get('failures') != want['failures']:
        out.append(f'domain_failures@{fn}')
    for fail in card.get('failures') or []:
        if not isinstance(fail, dict) or set(fail) != FAIL_KEYS or                 fail.get('stage') not in STAGES or                 fail.get('reason_code') not in REASON_CODES:
            out.append(f'domain_failure_shape@{fn}')
            break
    if card.get('translation_status') != want['translation_status']:
        out.append(f'domain_status@{fn}')
    return out


__all__ = ['check_cards']
