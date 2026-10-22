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

# Round four: per-route ownership for multi-route cards; key is (card_id, span) of the
# Duel.Destroy call itself, so same-function branch pairs bind independently.
ROUTES = '''
35699 86 1.1 desop
35699 104 1.2 spop
1580833 39 2.1 repop
1580833 59 1.1 desop
1953925 55 1.1 disop
1953925 81 1.3 desop
2196767 22 1.1 desop
2196767 29 1.3 desop
2526224 48 1.1 spsop
2526224 73 1.2 spop
2572890 41 1.2 activate1
3611830 88 2.1 desop
3611830 116 1.1 negop
3743515 47 1.1 desop
3743515 76 1.2 atkop
8540986 68 1.1 desop
8540986 90 1.3 desop2
9888196 63 1.1 desop1
9888196 83 1.2 desop2
10266279 60 2.1 drop
10266279 92 1.2 spop
11232355 44 1.1 desop
11232355 60 1.2 sdop
12670770 89 1.1 sdesop
12670770 134 1.3 spop
13331639 108 2.2 ddop
13331639 119 1.2 desop
14756848 87 1.2 desop
14756848 100 1.3 desop
14934922 71 1.1 activate
14934922 80 1.2 activate
15308295 72 2.1 ctop
15308295 101 1.3 desop
16313112 40 1.1 desop
16313112 92 1.2 desop2
17151328 67 1.1 desop
17151328 72 1.2 desop
17473466 53 2.1 negop
17473466 77 1.2 spop
'''
OWNERSHIP_ROUTES = {(int(cid), int(span)): tuple(map(int, group.split('.')))
                    for cid, span, group, _ in map(str.split, ROUTES.strip().splitlines())}

SKIPPED = {
    31386180: 'parser_split_both_groups_from_clause_2',
    38007649: 'parser_split_identical_scopes_both_groups',
    70355994: 'parser_split_clause_2_fragments_with_clause_1_noise',
    72162751: 'parser_split_both_groups_empty_scopes',
    72427512: 'parser_split_action_fragments_across_same_effect_groups',
    62892347: 'runtime_coin_branch_serves_both_clauses',
    70488851: 'runtime_label_branch_serves_both_clauses',
    3493058: 'identical_shape_atoms_across_dice_branches_no_order_proof',
    5133471: 'shared_handler_across_two_effects_shape_identical_groups',
}
