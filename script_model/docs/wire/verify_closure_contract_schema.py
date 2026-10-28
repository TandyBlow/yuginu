# -*- coding: utf-8 -*-
"""verify_closure_contract_schema — 字段合同键集/枚举/类型谓词。"""

RECORD_KEYS = {'id', 'obligation', 'claim', 'basis_id', 'representations',
               'evidence', 'deps', 'contract_versions'}
REP_KEYS = {'kind', 'artifact', 'identity', 'payload'}
IDENT_KEYS = {'path', 'function', 'script_sha256'}
EVIDENCE_KEYS = {'source_ptr', 'source_sha256', 'target_refs'}
REF_KEYS = {'path', 'artifact', 'key', 'ptr', 'sha256'}
DEP_KEYS = {'kind', 'key', 'domain_ref', 'primitive_id'}
OBLIGATIONS = {'O-ACTION', 'O-REPR-STRUCT', 'O-DECL-ATTR', 'O-TRIGGER',
               'O-CONDITION', 'O-COST', 'O-TARGET', 'O-OPERATION', 'O-LIMIT',
               'O-DURATION', 'O-REG', 'O-DEP', 'O-IDENT', 'O-FIDELITY',
               'O-UNCLASSIFIED-GAP'}
KIND_FOR = {'O-REPR-STRUCT': {'struct_slot'}, 'O-IDENT': {'identity_proof'},
            'O-DEP': {'dep_record'}, 'O-DECL-ATTR': {'decl_slot'},
            'O-TRIGGER': {'code_slot'},
            'O-CONDITION': {'handler_function'},
            'O-COST': {'handler_function'},
            'O-TARGET': {'handler_function'},
            'O-OPERATION': {'handler_function', 'value_expression'},
            'O-LIMIT': {'limit_slot'}, 'O-DURATION': {'duration_slot'},
            'O-REG': {'lifecycle_record'},
            'O-ACTION': {'atom_ref', 'action_ref'},
            'O-FIDELITY': {'fidelity_report'}}
PAYLOAD_KEYS = {
    'struct_slot': {'node_kind', 'child_keys', 'op', 'literal', 'const_ref',
                    'name'},
    'identity_proof': {'rule_id', 'chain', 'recv_kind'},
    'dep_record': {'target', 'args'},
    'decl_slot': {'role', 'effect_binding', 'arg'},
    'code_slot': {'effect_type', 'code', 'code_class', 'assembly_ctx'},
    'handler_function': {'definition', 'params', 'body_domain_id'},
    'value_expression': {'expr_kind', 'const_ref', 'name', 'parent_struct',
                         'note'},
    'limit_slot': {'count', 'code_expr', 'scope_flags'},
    'duration_slot': {'mask_members', 'count'},
    'lifecycle_record': {'creation', 'assembly', 'registration',
                         'runtime_context', 'source_ledger_refs'},
    'atom_ref': {'path', 'site', 'atom_type', 'function', 'script_sha256',
                 'relation'},
    'action_ref': {'primitive_id', 'args', 'reason', 'effect_note'},
    'fidelity_report': {'lua_inventory_sha256', 'v2_inventory_sha256',
                        'correspondences', 'mismatches'}}


STAGES = {'records', 'fold', 'verify', 'fidelity'}
REASON_CODES = {'missing_record', 'invented_key', 'dep_open',
                'exemption_undeclared', 'exemption_misapplied',
                'identity_mismatch', 'duplicate_claim', 'fidelity_mismatch',
                'roster_mismatch', 'primitive_out_of_contract',
                'cycle_unproved', 'domain_open'}


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _exact_keys(obj, keys):
    return isinstance(obj, dict) and set(obj) == keys
