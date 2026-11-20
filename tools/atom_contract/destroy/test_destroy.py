"""Negative cases for semantic attribution, helper provenance and unknown fields."""
import unittest
from .classify import attribute, reference_only
from .control_context import controls
from .graph import references, resolve_effects
from .helper_model import helper_source_records
from .implicit import DECL, META, contract_id
from .targets import describe


def n(s):
    return {'node': 'Name', 'id': s}


def lit(value):
    return {'node': 'Lit', 'value': value}


def field(obj, member):
    return {'node': 'Field', 'obj': n(obj), 'name': member}


def call(obj, member, *args):
    return {'node': 'Call', 'callee': field(obj, member), 'args': list(args)}


def step(expr, span=1):
    return {'node': 'CallStep', 'span': span, 'expr': expr}


class DestroyTests(unittest.TestCase):
    def test_call_and_derived_callee_reference_count_once(self):
        body = {'node': 'Block', 'body': [step(call('Duel', 'Destroy', n('g'), n('r')))]}
        refs = [r for r in references(body) if r[0] == 'Duel.Destroy']
        self.assertEqual(len(refs), 1)
        self.assertEqual(refs[0][-1], 'call')

    def test_callback_reference_is_not_an_executed_call(self):
        body = {'node': 'Block', 'body': [step(call('Group', 'ForEach', n('g'), field('Duel', 'Destroy')))]}
        refs = [r for r in references(body) if r[0] == 'Duel.Destroy']
        self.assertEqual([r[-1] for r in refs], ['reference'])

    def test_clone_does_not_inherit_from_different_creation_function(self):
        source = call('Effect', 'CreateEffect', n('c'))
        clone = {'node': 'Invoke', 'obj': n('e1'), 'method': 'Clone', 'args': []}
        script = {'functions': {'s.initial_effect': {'body': {'node': 'Block', 'body': [step(source, 2)]}},
                                's.other': {'body': {'node': 'Block', 'body': [step(clone, 20)]}}},
                  'effects': [{'node_id': 'e1', 'span': 2, 'origin': 'create', 'attrs': [
                      {'set': 'SetOperation', 'args': [field('s', 'op')]}], 'register': []},
                      {'node_id': 'e2', 'span': 20, 'origin': 'clone', 'clone_of': n('e1'),
                       'attrs': [], 'register': []}]}
        e = resolve_effects(script)
        self.assertEqual(e[1]['slots'], {})
        self.assertIn('clone_parent_unresolved', e[1]['unresolved'])

    def test_ambiguous_helper_effect_receiver_is_not_indexed(self):
        create = {'node': 'LocalAssign', 'span': 1, 'targets': [n('e1')],
                  'values': [call('Effect', 'CreateEffect', n('c'))]}
        script = {'functions': {'Auxiliary.test': {'body': {'node': 'Block', 'body': [create, create]}}}}
        self.assertEqual(helper_source_records(script), [])

    def test_dynamic_selector_locations_do_not_become_BOTH(self):
        expr = call('Duel', 'SelectTarget', n('tp'), n('f'), n('tp'), n('loc1'), n('loc2'), lit(1), lit(1), lit(None))
        result = describe(expr, {}, {'slots': {}}, {}, None)
        self.assertEqual(result['owner_relative_to_player'], 'unresolved')

    def test_related_subset_keeps_selection_upper_bound_without_minimum_guarantee(self):
        selector = call('Duel', 'SelectTarget', n('tp'), n('f'), n('tp'),
                        {'node': 'ConstRef', 'name': 'LOCATION_ONFIELD'},
                        {'node': 'ConstRef', 'name': 'LOCATION_ONFIELD'}, lit(1), lit(2), lit(None))
        functions = {'s.tg': ('path', 'hash', {'body': {'node': 'Block', 'body': [step(selector)]}})}
        expr = {'node': 'Invoke', 'obj': call('Duel', 'GetChainInfo', lit(0),
                {'node': 'ConstRef', 'name': 'CHAININFO_TARGET_CARDS'}), 'method': 'Filter',
                'args': [field('Card', 'IsRelateToEffect'), lit(None), n('e')]}
        result = describe(expr, {}, {'slots': {'target': 's.tg'}}, functions, None)
        self.assertEqual((result['quantity_min'], result['quantity_max']), (0, 2))

    def test_later_chaininfo_multi_return_is_not_treated_as_first_value(self):
        expr = call('Duel', 'GetChainInfo', lit(0), {'node': 'ConstRef', 'name': 'CHAININFO_TRIGGERING_LOCATION'},
                    {'node': 'ConstRef', 'name': 'CHAININFO_TARGET_CARDS'})
        self.assertEqual(describe(expr, {}, {'slots': {}}, {}, None)['status'], 'unresolved')

    def test_effect_owner_card_is_not_assumed_to_be_effect_handler(self):
        expr = {'node': 'Invoke', 'obj': n('e'), 'method': 'GetOwner', 'args': []}
        self.assertEqual(describe(expr, {'params': ['e']}, {'slots': {}}, {}, None)['status'], 'unresolved')

    def test_trigger_with_following_active_destruction_is_not_stripped(self):
        self.assertTrue(reference_only('这个回合被破坏的怪兽回到卡组。'))
        self.assertFalse(reference_only('这张卡被破坏时，场上1张卡破坏。'))
        self.assertFalse(reference_only('把对方场上1张卡破坏。'))

    def test_cost_flag_in_target_expression_does_not_classify_effect_reason_as_cost(self):
        card = {'raw': {'side': 'lua_only_raw'}, 'script': {}, 'types': {'DESTROY_MASS': 1}}
        card['script'] = {'source': 'present'}
        f = {'api': 'Duel.Destroy', 'mode': 'call', 'slot': 'operation', 'registered': True, 'route': 'A',
             'args': [call('Duel', 'SelectMatchingCard', {'node': 'ConstRef', 'name': 'REASON_COST'}),
                      {'node': 'ConstRef', 'name': 'REASON_EFFECT'}]}
        reason = attribute(card, {}, [], [f], [])[0]
        self.assertEqual(reason, 'text_DESTROY_MASS_coexists')

    def test_branch_and_loop_context_remains_symbolic(self):
        body = {'node': 'Block', 'body': [{'node': 'IfStep', 'span': 1, 'branches': [
            {'cond': n('ok'), 'body': {'node': 'Block', 'body': [{'node': 'WhileStep', 'span': 2,
             'cond': n('tc'), 'body': {'node': 'Block', 'body': [step(call('Duel', 'Destroy', n('tc')), 3)]}}]}}]}]}
        context = controls(body, '$.body[0].branches[0].body.body[0].body.body[0].expr')
        self.assertEqual(context['branch_guards'][0]['condition'], n('ok'))
        self.assertEqual(context['loops'][0]['kind'], 'WhileStep')
        self.assertEqual(context['early_return_semantics'], 'not_solved')

    def test_implicit_contracts_require_both_row_kind_and_payload_shape(self):
        atom = {'card_id': 1, 'ordinal': 0, 'row': 0, 'is_meta': False,
                'fields': {'declaration_payload': {'zone': 'FIELD', 'has_all': False}}}
        self.assertEqual(contract_id(atom), DECL)
        atom = {**atom, 'row': 1, 'is_meta': True,
                'fields': {'declaration_payload': {'zones': [], 'is_mandatory': False}}}
        self.assertEqual(contract_id(atom), META)
        atom['row'] = 0
        with self.assertRaises(ValueError):
            contract_id(atom)


if __name__ == '__main__':
    unittest.main()
