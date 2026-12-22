"""Search inputs for R6. This module never reads acceptance cases."""
from ..card_data import FILLERS
from ..r5 import specs
from .core import ELF_CAND, ELF_ORIG, MATH_CAND, MATH_ORIG, load_r6_deck

ELF_STARTERS = (13597785, 59581480, 56651978, 64491754,
                97556336, 70488851, 25661743)


def _single(deck, code, root):
    return specs.single_card_spec(deck, code, seed=7)


def _pair(deck, a, b, root):
    return specs.pair_spec(deck, a, b, seed=7)


def _natural(deck, seed, opp, root):
    return specs.opening_spec(deck, seed, opp_deck=opp, opp_seed=seed + 9000,
                              name=f"natural_{seed}")


def build_runs(root):
    root = list((root,))
    import pathlib
    root = pathlib.Path(root[0])
    math_c = load_r6_deck(MATH_CAND, root)
    math_o = load_r6_deck(MATH_ORIG, root)
    elf_c = load_r6_deck(ELF_CAND, root)
    elf_o = load_r6_deck(ELF_ORIG, root)
    runs = []

    def add(key, group, deck_name, spec, note):
        spec = dict(spec)
        spec["name"] = key
        runs.append({"key": key, "group": group, "deck": deck_name,
                     "spec": spec, "note": note,
                     "hand": list(spec["hand"]), "seed": spec.get("seed")})

    for deck_name, deck in ((MATH_CAND, math_c), (MATH_ORIG, math_o)):
        tag = "cand" if deck_name == MATH_CAND else "orig"
        add(f"math_{tag}_nat_7", "math", deck_name,
            _natural(deck, 7, elf_o, root), "natural 5-card seed 7")
        add(f"math_{tag}_single_36521307", "math", deck_name,
            _single(deck, 36521307, root), "single 圆武 + 4 fillers")
    add("math_cand_pair_36521307_64865", "math", MATH_CAND,
        _pair(math_c, 36521307, 64865, root), "圆武 + 电子界代码魔术师")
    add("math_cand_pair_36521307_20455229", "math", MATH_CAND,
        _pair(math_c, 36521307, 20455229, root), "圆武 + 防火防守者")
    for code in ELF_STARTERS:
        add(f"elf_cand_single_{code}", "elf_single", ELF_CAND,
            _single(elf_c, code, root), f"single starter {code}")
    add("elf_cand_nat_3", "elf", ELF_CAND,
        _natural(elf_c, 3, math_o, root), "natural 5-card seed 3")
    add("elf_orig_single_13597785", "elf_single", ELF_ORIG,
        _single(elf_o, 13597785, root), "original deck single 花诗")
    return runs
