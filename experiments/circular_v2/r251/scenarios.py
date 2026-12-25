"""Virtual scenarios A-Z for math correctness tests (section XVII)."""


def _a(i, requires=(), consumes=(), adds=(), **kw):
    d = {"id": i, "requires": list(requires), "consumes": list(consumes),
         "adds": list(adds)}
    d.update(kw)
    return d


def scenarios():
    out = []
    # A no-initial-resource cyclic search
    out.append({"name": "A_cycle_no_init", "atoms": [],
                "actions": [_a("a1", ["B"], [], ["A"]),
                            _a("a2", ["A"], [], ["B"])],
                "goals": ["B"]})
    out.append({"name": "A_cycle_with_init", "atoms": ["A"],
                "actions": [_a("a1", ["B"], [], ["A"]),
                            _a("a2", ["A"], [], ["B"])],
                "goals": ["B"]})
    # B one card provides two joint conditions
    out.append({"name": "B_one_card_two_conditions", "atoms": ["X"],
                "actions": [_a("a1", ["X"], [], ["G1"]),
                            _a("a2", ["X"], [], ["G2"])],
                "goals": ["G1", "G2"]})
    # C one entity cannot be paid twice
    out.append({"name": "C_entity_paid_twice", "atoms": ["X", "X"],
                "actions": [_a("a1", ["X"], ["X"], ["G1"]),
                            _a("a2", ["X"], ["X"], ["G2"])],
                "goals": ["G1", "G2"]})
    # D repeatable displayed attribute condition
    out.append({"name": "D_repeatable_condition", "atoms": ["A"],
                "actions": [_a("a1", ["A"], [], ["B"], limit=None),
                            _a("a2", ["B"], [], ["C"])],
                "goals": ["C"]})
    # E two starters compete for normal summon
    out.append({"name": "E_normal_summon_contention",
                "atoms": ["NS", "X", "Y"],
                "actions": [_a("a1", ["NS", "X"], ["NS"], ["G1"]),
                            _a("a2", ["NS", "Y"], ["NS"], ["G2"])],
                "goals": ["G1", "G2"]})
    # F two effects share one use count
    out.append({"name": "F_shared_use_count", "atoms": ["X"],
                "actions": [_a("a1", ["X"], [], ["G1"], group="g", limit=1),
                            _a("a2", ["X"], [], ["G2"], group="g", limit=1)],
                "goals": ["G1", "G2"]})
    # G search targets all in hand
    out.append({"name": "G_target_in_hand", "atoms": ["S", "T"],
                "actions": [_a("a1", ["S"], [], ["GT"], needs_no=["T"])],
                "goals": ["GT"]})
    # H must special summon first then self-lock
    out.append({"name": "H_lock_order", "atoms": ["A", "B"],
                "actions": [_a("a_lock", ["A"], [], ["LOCK"]),
                            _a("a_bad", ["B"], [], ["LOCK"]),
                            _a("a_use", ["B"], [], ["G"], needs_no=["LOCK"])],
                "goals": ["G"]})
    # I must activate lock first then use resource
    out.append({"name": "I_lock_then_use", "atoms": ["A", "B"],
                "actions": [_a("a_lock", ["A"], [], ["LOCK"]),
                            _a("a_use", ["B", "LOCK"], [], ["G"])],
                "goals": ["G"]})
    # J legal/illegal extra deck materials
    out.append({"name": "J_material_legality", "atoms": ["M_OK", "M_BAD"],
                "actions": [_a("a_ok", ["M_OK"], [], ["G"]),
                            _a("a_no", ["M_BAD"], [], ["G_ILLEGAL"])],
                "goals": ["G"]})
    # K link value sum vs material count conflict
    out.append({"name": "K_link_value_conflict",
                "atoms": ["A", "B", "C", "D"],
                "actions": [_a("a_bad", ["A", "B"], [], ["G2"]),
                            _a("a_ok", ["A", "B", "C"], [], ["G"])],
                "goals": ["G"]})
    # L synchro level dynamic change
    out.append({"name": "L_synchro_level", "atoms": ["TUNER", "NON"],
                "actions": [_a("a_syn", ["TUNER", "NON"], [], ["G"])],
                "goals": ["G"]})
    # M xyz material granted effect
    out.append({"name": "M_xyz_grant", "atoms": ["M1", "M2", "M3"],
                "actions": [_a("a_xyz", ["M1", "M2", "M3"],
                               ["M1", "M2", "M3"], ["XYZ", "MAT"]),
                            _a("a_detach", ["MAT"], [], ["G"])],
                "goals": ["G"]})
    # N three candidate impedances share two resources
    out.append({"name": "N_three_share_two",
                "atoms": ["R1", "R2"],
                "actions": [_a("a1", ["R1"], [], ["G1"]),
                            _a("a2", ["R2"], [], ["G2"]),
                            _a("a3", ["R1", "R2"], [], ["G3"])],
                "goals": ["G1", "G2"]})
    # O joint goal needs fewer starting resources than sum
    out.append({"name": "O_joint_sharing", "atoms": ["S"],
                "actions": [_a("a1", ["S"], [], ["G1", "G2"])],
                "goals": ["G1", "G2"]})
    # P individually possible but joint unreachable
    out.append({"name": "P_individually_not_joint", "atoms": ["X"],
                "actions": [_a("a1", ["X"], ["X"], ["G1"]),
                            _a("a2", ["X"], ["X"], ["G2"])],
                "goals": ["G1", "G2"]})
    # Q fewer starting cards but more deck targets
    out.append({"name": "Q_fewer_start_more_targets",
                "atoms": ["S", "A", "B"],
                "actions": [_a("a1", ["S"], [], ["G1"], targets=["T1"]),
                            _a("a1b", ["S"], [], ["G2"], targets=["T2"]),
                            _a("a2", ["A", "B"], [], ["G1", "G2"])],
                "goals": ["G1", "G2"]})
    # R random access cannot guarantee goal
    out.append({"name": "R_random_no_guarantee", "atoms": ["S"],
                "actions": [_a("a1", ["S"], [], ["G"], random=True)],
                "goals": ["G"]})
    # S mandatory vs optional trigger
    out.append({"name": "S_optional_trigger", "atoms": ["S"],
                "actions": [_a("a1", ["S"], [], ["G"],
                               optional_opponent=True)],
                "goals": ["G"]})
    # T cross-turn trap
    out.append({"name": "T_cross_turn_trap", "atoms": ["TRAP"],
                "actions": [_a("a_set", ["TRAP"], [], ["SET_T"]),
                            _a("a_act", ["SET_T"], [], ["G"], turn=2)],
                "goals": ["G"]})
    # U one effect multiple control-flow branches
    out.append({"name": "U_branch_choice", "atoms": ["X"],
                "actions": [_a("a1", ["X"], [], ["G1"], group="eff", limit=1),
                            _a("a2", ["X"], [], ["G2"], group="eff", limit=1)],
                "goals": ["G1", "G2"]})
    # V resource cycle and use-count reset
    out.append({"name": "V_resource_cycle", "atoms": ["A"],
                "actions": [_a("a1", ["A"], ["A"], ["B"], limit=None),
                            _a("a2", ["B"], [], ["A"], limit=None),
                            _a("a3", ["B"], [], ["G"])],
                "goals": ["G"]})
    # W same card identity and effect jointly contribute
    out.append({"name": "W_same_card_joint", "atoms": ["C"],
                "actions": [_a("a1", ["C"], [], ["G1"], group="e1", limit=1),
                            _a("a2", ["C"], [], ["G2"], group="e2", limit=1)],
                "goals": ["G1", "G2"]})
    # X non-standard win condition
    out.append({"name": "X_alt_win", "atoms": ["C1", "C2", "C3", "C4", "C5"],
                "actions": [_a("a_win", ["C1", "C2", "C3", "C4", "C5"],
                               ["C1", "C2", "C3", "C4", "C5"], ["WIN"])],
                "goals": ["WIN"]})
    # Y opponent resource conditions contradictory
    out.append({"name": "Y_opp_contradiction",
                "atoms": ["OPP_HAND", "OPP_NOHAND"],
                "actions": [_a("a1", ["OPP_HAND"], [], ["G1"]),
                            _a("a2", ["OPP_NOHAND"], [], ["G2"],
                               needs_no=["OPP_HAND"])],
                "goals": ["G1", "G2"]})
    # Z zero candidate capabilities cannot meet 6 goals
    out.append({"name": "Z_zero_capabilities", "atoms": [],
                "actions": [],
                "goals": ["G1", "G2", "G3", "G4", "G5", "G6"]})
    return out
