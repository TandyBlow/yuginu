"""Narrow local binding certificates and explicit residual ownership candidates."""
from ..common import dumps
from ..destroy.targets import symbols
from .flow import negation_guard
from .observed import schedule
from .ownership import OWNERSHIP, OWNERSHIP_ROUTES
from .reviews116 import REVIEWS

REMOVAL = {'DESTROY', 'DESTROY_MASS', 'NEGATE_EFFECT_AND_DESTROY',
           'NEGATE_ACTIVATION_AND_DESTROY', 'SELF_DESTRUCT_AS_CONSEQUENCE'}
MANUAL = {5318639, 43898403, 4206964, 66788016, 97169186, 56120475, 12580477}


def groups(card):
    result = {}
    for atom in card['atoms']:
        if atom['type'] in REMOVAL:
            result.setdefault((atom['row'], atom['effect_id']), []).append(atom)
    return result


def strict_mass(atom, fact):
    """Only whole unfiltered monster populations with a complete simple text scope."""
    target = fact.get('target_provenance', {})
    if target.get('population') != 'matching_group_dynamic' or target.get('binding', {}).get('conditional'):
        return False
    filt = target.get('filter')
    if filt not in [None, {'node': 'Lit', 'value': None},
                    {'node': 'Field', 'obj': {'node': 'Name', 'id': 'aux'}, 'name': 'TRUE'}]:
        return False
    if target.get('player') != {'node': 'Name', 'id': 'tp'}:
        return False
    if target.get('excluded_card') not in [None, {'node': 'Lit', 'value': None}]:
        return False
    owner = atom['fields']['target_owner']['name']
    if owner != target.get('owner_relative_to_player'):
        return False
    for loc in ['own_location', 'opponent_location']:
        if target.get(loc) not in [{'node': 'Lit', 'value': 0}, {'node': 'ConstRef', 'name': 'LOCATION_MZONE'}]:
            return False
    scopes = atom['fields']['scopes_groups']
    return len(scopes) == 1 and any(s['scope_type'] == 'CARD_TYPE' and s['value'] == 'MONSTER' for s in scopes[0]) and all(
        s['scope_type'] in ['CARD_TYPE', 'CONTROL'] and not s.get('self_excluded') and not s.get('exclude_exact_name')
        and s.get('operator') == 'EQ' and (s['scope_type'] != 'CARD_TYPE' or s['value'] == 'MONSTER') for s in scopes[0])


def source_safe(definition, mass=False):
    from ..lua_evidence import walk, name
    if definition.get('params', [])[:5] != ['e', 'tp', 'eg', 'ep', 'ev']:
        return False
    for path, node, span, ancestors in walk(definition.get('body', {})):
        if node.get('node') in ['Assign', 'LocalAssign'] and any(
                name(t) in ['eg', 'ev'] for t in node.get('targets', [])):
            return False
        if mass and node.get('node') == 'Invoke' and node.get('method') in [
                'Merge', 'Sub', 'AddCard', 'RemoveCard', 'Clear', 'FilterSelect', 'Remove']:
            return False
        if mass and node.get('node') == 'Call' and name(node.get('callee')) not in [
                'Duel.GetMatchingGroup', 'Duel.GetFieldGroup', 'Duel.Destroy', 'Duel.Hint',
                'Duel.BreakEffect', 'Duel.SelectYesNo', 'Duel.GetCurrentPhase']:
            return False
        if mass and node.get('node') == 'Invoke' and node.get('method') not in [
                'GetCount', 'GetHandler', 'IsRelateToEffect', 'IsFaceup', 'IsDisabled']:
            return False
    return True


def decisions(card, evidence, functions):
    candidates = groups(card)
    results = []
    cid = card['card_id']
    for fact in evidence['lua_facts']:
        if fact['mode'] != 'call':
            continue
        phase = schedule(fact)
        group_choices = list(candidates)
        method = 'unresolved_ownership'
        scope = 'none'
        relation = 'local_correspondence'
        if cid in REVIEWS:
            group, kind = REVIEWS[cid]
            group_choices = [tuple(map(int, group.split('.')))] if group != 'raw' else []
            method = 'manual_source_clause_correspondence'
            scope = 'raw_clause_only' if group == 'raw' else 'local_clause_not_full_contract'
            if group == 'raw' or kind.startswith('script_') or kind == 'delegated_option':
                relation = 'local_source_context_only'
                method = ('manual_raw_clause_anchor' if group == 'raw' else
                          'manual_script_extra_branch' if kind.startswith('script_') else 'manual_delegated_option_context')
                if group != 'raw':
                    scope = 'source_branch_context_without_ordinary_text_destroy_correspondence'
        elif cid in MANUAL and phase == 'operation_call_path':
            group_choices = [(1, 1)]
            method, scope = 'manual_source_clause_correspondence', 'local_clause_not_full_contract'
        elif cid in OWNERSHIP and phase == 'operation_call_path':
            group_choices = [OWNERSHIP[cid]]
            method, scope = 'manual_ownership_correspondence', 'local_clause_not_full_contract'
        elif (cid, fact['fact_id']) in OWNERSHIP_ROUTES and phase == 'operation_call_path':
            group_choices = [OWNERSHIP_ROUTES[(cid, fact['fact_id'])]]
            method, scope = 'manual_ownership_correspondence', 'local_clause_not_full_contract'
        elif phase == 'operation_call_path' and fact['route'] == 'A' and fact['api'] == 'Duel.Destroy':
            definition = functions.get(fact['function'], ('', '', {}))[2]
            guard = negation_guard(fact, definition)
            expected = {'Duel.NegateEffect': 'NEGATE_EFFECT_AND_DESTROY',
                        'Duel.NegateActivation': 'NEGATE_ACTIVATION_AND_DESTROY'}.get(guard)
            eligible = [key for key, atoms in candidates.items() if any(a['type'] == expected for a in atoms)]
            if expected and len(eligible) == 1 and source_safe(definition) and fact['args'][0] == {'node': 'Name', 'id': 'eg'}:
                group_choices = eligible
                method, scope = 'unique_negation_guard_and_legacy_clause', 'negation_and_destruction_event_group_only'
            else:
                eligible = [key for key, atoms in candidates.items() if any(
                    a['type'] == 'DESTROY_MASS' and strict_mass(a, fact) and source_safe(definition, mass=True) for a in atoms)]
                if len(eligible) == 1:
                    group_choices = eligible
                    method, scope = 'unique_unfiltered_monster_population', 'action_owner_location_only'
                elif len(group_choices) == 1:
                    method = 'single_group_candidate_not_proof'
        results.append({'card_id': cid, 'fact_id': fact['fact_id'], 'source_effect_ref': fact['effect_ref'],
            'slot': fact['slot'], 'schedule': phase, 'text_groups': dumps(group_choices),
            'binding_method': method, 'binding_scope': scope,
            'binding_status': relation if scope != 'none' else 'unresolved',
            'whole_effect_equivalent': None, 'grade': '',
            'source_ref': f'{fact["source_path"]}::{fact["function"]}:{fact["span"]}:{fact["json_path"]}',
            'remaining': 'Control flow, eligibility, labels/grants, instance identity and eight field contracts remain separately audited.'})
    return results
