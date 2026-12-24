"""Paired deck replacement designs and YDK mutation helpers."""
import os

from . import decks


def find_key(key_sub):
    for key, path in decks.key_deck_paths().items():
        if key_sub in key:
            return path
    raise KeyError(key_sub)


def modify_main(base_path, removals, additions, out_dir, name):
    d = decks.parse_ydk(base_path)
    main = list(d["main"])
    for code in removals:
        if code not in main:
            raise ValueError(f"cannot remove missing {code} from {base_path}")
        main.remove(code)
    main.extend(additions)
    if len(main) != 40:
        raise ValueError(f"main size {len(main)} != 40")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{name}.ydk")
    decks.write_ydk(out, main, d["extra"], d["side"])
    return out, d["main"], main


def pair_designs(out_dir):
    yuan = find_key("原神.ydk")
    yao = find_key("耀圣.ydk")
    r11 = find_key("yaosheng_r11_candidate.ydk")
    r10 = find_key("expanded_full.ydk")
    specs = [
        ("A1_circular_3_2", yuan, yao, [36521307], [97268402],
         "remove 1 斩机 圆武 add 1 效果遮蒙者"),
        ("A2_circular_3_1", yuan, yao, [36521307, 36521307],
         [97268402, 23434538], "remove 2 斩机 圆武 add 效果遮蒙者 + 增殖的G"),
        ("A3_circular_3_0", yuan, yao, [36521307] * 3,
         [97268402, 23434538, 10045474],
         "remove 3 斩机 圆武 add 效果遮蒙者 + 增殖的G + 无限泡影"),
        ("B1_starter_3_2", yao, yuan, [13597785], [23434538],
         "remove 1 耀圣之花诗 卢西娜 add 1 增殖的G"),
        ("B2_starter_3_1", yao, yuan, [13597785] * 2,
         [23434538, 59438930],
         "remove 2 耀圣之花诗 卢西娜 add 增殖的G + 幽鬼兔"),
        ("B3_starter_3_0", yao, yuan, [13597785] * 3,
         [23434538, 59438930, 94145021],
         "remove 3 耀圣之花诗 卢西娜 add 增殖的G + 幽鬼兔 + 小丑与锁鸟"),
        ("C1_yushen_more", yao, yuan, [12375297], [10266279],
         "remove 1 耀圣诗之狱神精 add 1 狱神影精-朱诺白化精"),
        ("C2_yaosheng_more", yao, yuan, [10266279], [12375297],
         "remove 1 狱神影精-朱诺白化精 add 1 耀圣诗之狱神精"),
        ("D1_remove_combo_add_generic", yuan, yao, [87804365],
         [97268402], "remove 1 斩机超阶乘 add 1 效果遮蒙者"),
        ("D2_remove_piece_add_generic", yuan, yao, [17946349],
         [97268402], "remove 1 斩机 径武 add 1 效果遮蒙者"),
        ("E1_remove_generic_add_combo", yuan, yao, [94145021],
         [17946349], "remove 1 小丑与锁鸟 add 1 斩机 径武"),
        ("F1_witch_partner_add", yuan, yao, [14558127, 10045474],
         [36458063, 7868571],
         "remove 灰流丽 + 无限泡影; add 魔女的一击 + 炼装勇士·银鸟 (R13 partner)"),
        ("G1_human_vs_r11", yao, yuan, None, None,
         "human 耀圣.ydk vs R11 candidate 耀圣 deck"),
        ("G2_human_vs_r10", yao, yuan, None, None,
         "human 耀圣.ydk vs R10 expanded_full deck"),
    ]
    out = []
    for name, base, opp, rem, add, note in specs:
        if name == "G1_human_vs_r11":
            mod_path = r11
            base_copy, mod_copy = base, r11
            removed, added = [], []
        elif name == "G2_human_vs_r10":
            mod_path = r10
            base_copy, mod_copy = base, r10
            removed, added = [], []
        else:
            mod_path, base_main, mod_main = modify_main(
                base, rem, add, out_dir, name)
            base_copy, mod_copy = base, mod_path
            removed, added = rem, add
        out.append({
            "name": name, "note": note, "base_deck": base_copy,
            "mod_deck": mod_copy, "opp_deck": opp,
            "removed": removed, "added": added,
            "removed_cards": [{"code": c, "name": decks.card_name(c)}
                              for c in removed],
            "added_cards": [{"code": c, "name": decks.card_name(c)}
                            for c in added],
        })
    return out


def diff_cards(deck_a, deck_b):
    from collections import Counter
    ca = Counter(decks.parse_ydk(deck_a)["main"])
    cb = Counter(decks.parse_ydk(deck_b)["main"])
    keys = set(ca) | set(cb)
    return [{"code": c, "name": decks.card_name(c),
             "base": ca.get(c, 0), "mod": cb.get(c, 0),
             "delta": cb.get(c, 0) - ca.get(c, 0)}
            for c in sorted(keys) if ca.get(c, 0) != cb.get(c, 0)]
