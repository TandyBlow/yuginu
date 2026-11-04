"""Manual route-to-clause ownership reviews of two-candidate unresolved cards.

Each entry narrows one operation-path Duel.Destroy route to the text effect group
whose clause the reviewed source routine implements. Clause correspondence only:
generated handlers, selection bounds, eligibility and the eight field contracts
stay separately audited. Cards where both candidate groups plausibly derive from
one parser-split clause, or where one runtime branch serves two clauses, are
deliberately absent (SKIPPED) and stay unresolved.
"""
REVIEWS = '''
1764972 1.1 delayed
5861892 1.3 negate_effect
5973663 1.3 selected
6728559 1.4 filtered_mass
7852509 1.2 selected
10669138 1.1 opponent_field_mass
10875327 1.5 conditional_mass
12289247 2.1 self_destroy_then_pendulum
14553285 1.1 conditional_mass
18634367 1.1 self_destroy_then_revive
18897163 1.3 variable_targets
20281581 1.1 selected
22011689 1.3 selected
25072579 1.2 variable_targets
27015862 1.2 selected
28373620 1.2 selected
31241087 1.1 select2_destroy_then_self_ss
33212663 1.4 filtered_mass
33280639 1.1 delayed
33900648 1.4 selected
34379489 1.1 replace_self
34481518 1.2 selected
37115575 1.4 conditional_mass
40139997 1.1 conditional_mass
40634253 1.1 variable_targets
42427230 1.1 variable_targets
48736598 1.2 selected
49407319 1.2 self_trigger
58132856 1.1 selected
61374414 1.3 delayed
66518509 1.2 selected
67159705 1.3 selected
67745632 1.1 target_then_optional_other
69529567 1.1 conditional_self
76794549 2.1 self_destroy_then_pendulum
'''
OWNERSHIP = {int(cid): tuple(map(int, group.split('.')))
             for cid, group, _ in map(str.split, REVIEWS.strip().splitlines())}

# Round four onward: per-fact ownership for multi-route cards. Key is (card_id, fact_id) —
# unique per ledger row, so same-span branch pairs bind independently and (card_id, span) is
# provably non-injective (110 duplicate spans over 107 cards; 5133471's two facts share span 40).
# META keeps (span, function, json_path) for review traceability; the round verify cross-checks
# every META triple against the ledger source_ref, so stale entries AND swapped same-span
# bindings both fail loudly (json_path is the AST anchor per fact).
ROUTES_SOURCE_MODULES = ['.routes_45', '.routes_67']
OWNERSHIP_ROUTES = {}
OWNERSHIP_ROUTE_META = {}
for _mod_name in ROUTES_SOURCE_MODULES:
    import importlib
    _mod = importlib.import_module(_mod_name, __package__)
    for _cid, _fid, _span, _fn, _group, _jp in _mod.entries():
        assert (_cid, _fid) not in OWNERSHIP_ROUTES, (_cid, _fid)
        OWNERSHIP_ROUTES[(_cid, _fid)] = _group
        OWNERSHIP_ROUTE_META[(_cid, _fid)] = (_span, _fn, _jp)
SKIPPED = {
    31386180: 'parser_split_both_groups_from_clause_2',
    38007649: 'parser_split_identical_scopes_both_groups',
    70355994: 'parser_split_clause_2_fragments_with_clause_1_noise',
    72162751: 'parser_split_both_groups_empty_scopes',
    72427512: 'parser_split_action_fragments_across_same_effect_groups',
    62892347: 'runtime_coin_branch_serves_both_clauses',
    70488851: 'runtime_label_branch_serves_both_clauses',
    5133471: 'shared_handler_across_two_effects_shape_identical_groups',
    30118200: 'shared_handler_across_two_effects_needs_effect_attribution',
    38275183: 'shared_handler_across_two_bullet_options_needs_effect_attribution',
    39109382: 'shared_handler_across_two_effects_needs_effect_attribution',
    68077936: 'shared_handler_across_two_effects_needs_effect_attribution',
    99940363: 'shared_handler_across_two_effects_identical_set_card_targets',
}
