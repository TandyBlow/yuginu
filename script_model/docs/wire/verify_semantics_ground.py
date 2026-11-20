"""S1a 冻结表 20 行地面真值（verifier 数据面，独立于检查逻辑）。"""

A = ("attributed", "call_chain", 0, "operation")
GROUND = {
    ("c40456412.lua", "c40456412.spop"): A, ("c82768499.lua", "c82768499.desop"): A,
    ("c96352712.lua", "s.destroy"): A,
    ("c48386462.lua", "s.destroy"): ("attributed", "attr_registration", 0, "operation"),
    ("c50669347.lua", "c50669347.desop"): ("attributed", "attr_registration", 0, "operation"),
    ("c69217334.lua", "c69217334.desop"): ("attributed", "attr_registration", 2, "operation"),
    ("c16310544.lua", "c16310544.extraop"): ("attributed_candidate", "aux_factory", 0,
                                             "slot_semantics_undeclared"),
    ("c23459650.lua", "c23459650.extraop"): ("unattributed", None, None, "aux_created_effect_untracked"),
    ("c90050480.lua", "c90050480.retop"): ("unattributed", None, None, "aux_created_effect_untracked"),
    ("c30339825.lua", "s.activate"): ("unattributed", None, None, "closure_returned"),
    ("utility.lua", "Auxiliary.LabrynthDestroyOp"): ("unattributed", None, None, "lib_definition"),
    ("utility.lua", "Auxiliary.RemoveOperation"): ("unattributed", None, None, "lib_definition"),
    ("utility.lua", "Auxiliary.EPDestroyOperation"): ("unattributed", None, None, "lib_definition"),
}
CCO_ROWS = {
    ("c25072579.lua", "s.repop"): (0, "s.chop"),
    ("c53589300.lua", "s.repop"): (3, "s.chop"),
    ("c62318994.lua", "s.repop"): (1, "s.chop"),
    ("c69840739.lua", "c69840739.repop"): (0, "c69840739.chop"),
    ("c77297908.lua", "c77297908.repop"): (2, "c77297908.chop"),
    ("c80453041.lua", "s.repop"): (4, "s.chop"),
    ("c84442536.lua", "c84442536.repop"): (0, "c84442536.activate"),
}
for (_tail, _fn) in CCO_ROWS:
    GROUND[(_tail, _fn)] = ("unattributed", None, None,
                            "runtime_replacement_target")
