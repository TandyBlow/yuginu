"""Frozen R25.8 research questions and acceptance split configuration."""
from experiments.circular_v2.r258 import paths as P

QUESTIONS = (
    "Why could R25.6 not distinguish 怨念/影灵衣/灰流丽/增殖的G?",
    "How does the corrected evaluation distinguish those cards?",
    "Where does each card act on opponent events?",
    "Which cards have high P_have but low P_legal?",
    "Which activations succeed with zero blocking benefit?",
    "How often does replan recover after the original route is interrupted?",
    "How do timing differences show up?",
    "When does interference produce unexpected help?",
    "What are Maxx C's actual resource gains?",
    "How does real two-handtrap joint blocking work?",
    "What is the marginal value of duplicate copies?",
    "How large is the omniscient vs public-info gap?",
    "How do handtrap choices differ between yaosheng and zhanji?",
    "Does the new evaluation change empty-deck construction?",
    "Does card-ID order still decide copy counts?",
    "What counts and environments does the autonomous builder choose?",
    "How does our startup change?",
    "What improves or regresses versus the old deck?",
    "What handtrap semantic gaps remain?",
    "Can the evaluation extend to more opponents?",
    "Is compute cost feasible?",
    "What practical issues come next?",
)

ACCEPTANCE = {
    "schema": "r258_frozen_acceptance_v1",
    "questions": list(QUESTIONS),
    "frozen_r256_case": {
        "deck": "r256_results/decks/exp_A_target_laplace.ydk",
        "replace": "87988305 x3 + 88240999 x1 -> 14558127 x3 + 23434538 x1",
        "expected_equal_keys": ["target", "startup", "handtrap", "robust",
                                "routes", "caps", "extra_used"],
        "expected_alt_vec": {"target": 0.319806, "startup": 0.426861,
                             "handtrap": 0.639311, "robust": 0.068985,
                             "routes": 4.270237, "caps": 2.721961,
                             "extra_used": 3.115635},
    },
    "splits": {
        "debug_targeted": {"seeds": [1, 2, 3, 71001, 77700]},
        "env_probe_dev": {"seed0": 50000, "n_natural": 100},
        "builder": {"seed": 258, "max_evals": 130, "max_iters": 6},
        "acceptance_hands": {"seed": 91000, "n_hands": 200},
        "acceptance_replan": {"seed0": 92000, "n_samples": 12},
        "acceptance_synergy": {"seed0": 95000, "seeds_per_pair": 2},
    },
    "note": "acceptance seeds are disjoint from env_probe/dev/build seeds",
}


def write_frozen():
    return P.write_json(P.OUT / "acceptance" / "frozen_questions.json",
                        ACCEPTANCE)
