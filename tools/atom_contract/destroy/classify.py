"""Evidence-based attribution labels; none asserts whole-card field equivalence."""
import re
from ..lua_evidence import name, walk
from .targets import symbols


def code_facts(effects):
    return [{'effect_ref': e['effect_ref'], 'code': code, 'span': e['span'],
             'registered': bool(e['register']), 'owner': e['owner'],
             'source_path': e.get('source_path', 'same_card_script'),
             'constructor_call_chain': e.get('constructor_call_chain', [])}
            for e in effects for code in symbols(e['attrs'].get('SetCode', []))]


def clause_kind(text):
    # Exactly one destruction mention prevents swallowing a later active destruction clause.
    if len(re.findall('破坏', text)) != 1:
        return ''
    if re.search(r'(?:不会|不被|不能被|防止|免受)[^。，；]{0,25}破坏', text):
        return 'protection'
    if re.search(r'(?:被[^。，；]{0,20}破坏[^。，；]{0,20}(?:时|场合)|战斗破坏[^。，；]{0,20}时)', text):
        return 'trigger'
    if re.search(r'(?:未被破坏|没有被破坏|破坏的怪兽|破坏的卡|破坏数量|破坏的数量)', text):
        return 'reference'
    return ''


def reference_only(text):
    """Strip explicit noun-name and passive/relative-clause occurrences only."""
    if '破坏' not in text:
        return False
    clean = re.sub(r'「[^」]*」', '', text)
    patterns = [
        r'[^。；，]{0,70}(?:被|因为卡的效果|战斗)[^。；，]{0,35}破坏[^。；，]{0,35}(?:时|的场合)',
        r'(?:被|没被|未被|没有被)[^。；，]{0,24}破坏(?:送去墓地)?的[^。；，]{0,18}(?:怪兽|卡)',
        r'(?:被|没被|未被|没有被)[^。；，]{0,10}破坏',
        r'(?:战斗)?破坏的(?:那[只张]|怪兽|卡|数量)', r'破坏数量', r'让这张卡破坏的怪兽']
    for pattern in patterns:
        clean = re.sub(pattern, '', clean)
    return '破坏' not in clean


def attribute(card, trace, effects, facts, gaps):
    side, script = card['raw']['side'], card['script']
    findings = []
    if not script:
        return 'pool_missing_script', ['No same-ID script in frozen ZIP and V2.'], 'pool_issue', findings
    codes = code_facts(effects)
    code_set = {r['code'] for r in codes if r['registered']}
    active = [f for f in facts if f.get('api') == 'Duel.Destroy' and f['mode'] == 'call'
              and f['slot'] == 'operation' and f['registered']]
    helper = [f for f in active if f['route'] == 'B']
    other = [f for f in facts if f.get('api') != 'Duel.Destroy' and f['mode'] == 'call']
    text = '\n'.join(a['removal_input'] for a in trace.get('atoms', []) if a['type'] == 'DESTROY')
    types = set(card['types'])
    if helper:
        findings.append('same_version_helper_destroy_source')
    if other:
        findings.append('other_api_has_REASON_DESTROY')
    if gaps:
        findings.append('helper_or_callback_gaps_remain')
    if side == 'text_only_raw':
        if helper:
            return 'lua_indirect_destroy', ['Registered operation reaches same-version helper Destroy.'], 'route_attributed_fields_pending', findings
        if other:
            return 'other_api_destruction_reason', ['Non-Destroy API explicitly carries REASON_DESTROY.'], 'semantic_scope_pending', findings
        if 'EFFECT_SELF_DESTROY' in code_set and '这张卡破坏' in text:
            return 'automatic_self_destroy_rule', ['Registered EFFECT_SELF_DESTROY and text self-destruction clause.'], 'rule_action_distinction', findings
        if {'EFFECT_DESTROY_REPLACE', 'EFFECT_DESTROY_SUBSTITUTE'} & code_set and '代替' in text:
            return 'destruction_replacement', ['Text replacement clause and registered destruction replacement/substitute code.'], 'replacement_action_distinction', findings
        exact_clauses = [a['removal_input'] for a in trace.get('atoms', []) if a['type'] == 'DESTROY']
        if exact_clauses and all('破坏' not in re.sub(r'「[^」]*」', '', t) for t in exact_clauses):
            return 'card_name_mention_emitted_as_action', ['All destruction tokens occur inside quoted card/archetype names.'], 'clause_type_attributed', findings
        if 'EFFECT_BATTLE_DESTROY_REDIRECT' in code_set:
            return 'battle_destroy_destination_redirect', ['Registered battle-destruction destination redirect; no direct effect Destroy source call.'], 'redirect_action_distinction', findings
        clauses = [clause_kind(a['removal_input']) for a in trace.get('atoms', []) if a['type'] == 'DESTROY']
        trigger_evidence = any(c.startswith('EVENT_') and any(x in c for x in ['DESTROY', 'GRAVE', 'BATTLE']) for c in code_set)
        protection = bool({'EFFECT_INDESTRUCTABLE_EFFECT', 'EFFECT_INDESTRUCTABLE_BATTLE'} & code_set)
        if clauses and all(c in ['trigger', 'reference'] for c in clauses) and trigger_evidence:
            return 'trigger_or_reference_emitted_as_action', ['Single destruction mention belongs to trigger/reference; Lua supplies event code.'], 'clause_type_attributed_lua_closure_pending' if gaps else 'clause_type_attributed', findings
        if clauses and all(c == 'protection' for c in clauses) and protection:
            return 'protection_emitted_as_action', ['Single destruction mention is protection; Lua supplies indestructibility code.'], 'clause_type_attributed', findings
        if exact_clauses and all(reference_only(t) for t in exact_clauses):
            return 'destruction_history_or_trigger_reference', ['Every destruction token is in an explicit passive, trigger, relative clause or quoted name; source callbacks/codes retained separately.'], 'clause_type_attributed_lua_closure_pending' if gaps else 'clause_type_attributed', findings
        return 'unresolved_text_lua_action_difference', ['Source clauses, registered codes and callback paths inspected; no complete attribution.'], 'unresolved', findings
    if side == 'lua_only_raw':
        cost = [f for f in facts if f.get('api') == 'Duel.Destroy' and
                (f['slot'] == 'cost' or 'REASON_COST' in symbols(f.get('args', [])[1:2]))]
        if cost:
            other_active = [f for f in active if 'REASON_COST' not in symbols(f.get('args', [])[1:2])]
            return ('mixed_cost_and_effect_destroy' if other_active else 'cost_destroy_path'), ['Cost slot or explicit REASON_COST; inspect every remaining path separately.'], 'cost_operation_split_pending', findings
        if not active:
            return 'non_operation_or_unbound_destroy', ['No directly registered operation path established; target/condition/value/unowned paths retained.'], 'unresolved', findings
        if 'DESTROY_MASS' in types:
            return 'text_DESTROY_MASS_coexists', ['Text represents mass destruction separately; exact effect binding is still required.'], 'representation_attributed_binding_pending', findings
        if {'NEGATE_EFFECT_AND_DESTROY', 'NEGATE_ACTIVATION_AND_DESTROY'} & types:
            return 'text_composite_negate_destroy', ['Text has a composite negate-and-destroy atom.'], 'representation_attributed_binding_pending', findings
        if 'SELF_DESTRUCT_AS_CONSEQUENCE' in types or 'PASSIVE_CONDITIONAL_SELF_DESTROY' in types:
            return 'text_self_destroy_representation', ['A separate self-destruction representation exists.'], 'representation_attributed_binding_pending', findings
        return 'operation_destroy_without_exact_text_type', ['Operation Destroy is present; exact text DESTROY is absent.'], 'unresolved_effect_binding', findings
    return 'both_present_fields_require_binding', ['All candidate pairs require target, quantity, scope and ownership verification.'], 'unresolved_field_equivalence', findings
