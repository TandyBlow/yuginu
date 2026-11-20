# -*- coding: utf-8 -*-
"""verify_closure_contract_evidence — 证据面：源指针/SHA/target_refs。"""
from verify_closure_common import try_resolve
from verify_closure_context import doc_at, sha_of
from verify_closure_contract_schema import (EVIDENCE_KEYS, REF_KEYS,
                                            _exact_keys)
from verify_closure_expect_deps import expected_refs


def check_evidence(record, ctx):
    out = []
    rid = record['id']
    ev = record.get('evidence') or {}
    if not _exact_keys(ev, EVIDENCE_KEYS):
        return [f'evidence_keys@{rid}']
    if ev.get('source_ptr') != ctx['ptr']:
        out.append(f'evidence_ptr@{rid}')
    if ev.get('source_sha256') != sha_of(ctx['path']):
        out.append(f'evidence_sha@{rid}')
    refs = ev.get('target_refs')
    if not isinstance(refs, list):
        return out + [f'target_refs_type@{rid}']
    if refs != expected_refs(record, (record['representations'] or [{}])[0]
                             .get('payload') or {}):
        out.append(f'target_refs@{rid}')
    for ref in refs:
        if not _exact_keys(ref, REF_KEYS):
            out.append(f'target_ref_shape@{rid}')
            continue
        if ref.get('sha256') != sha_of(ref.get('path')) or \
                try_resolve(doc_at(ref.get('path')), ref.get('ptr')) is None:
            out.append(f'target_ref_identity@{rid}')
    return out
