"""P10 interference taxonomy, handtrap probes and deck-level interference audit."""
import re

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r257 import cases_common as RC

from . import paths as P

RC.CASES = P.ENGINE / "cases"
P.ensure(RC.CASES)

BE = 89631139
HANDTRAPS_7 = {
    "ash": 14558127, "maxx_c": 23434538, "fuwalos_bird_g": 42141493,
    "veiler": 97268402, "droll": 94145021, "imperm": 10045474,
    "nibiru": 27204311,
}
HUMAN_15 = {"灰流丽": 3, "增殖的G": 3, "欢聚友伴·茸茸长尾山雀": 3,
            "效果遮蒙者": 3, "小丑与锁鸟": 3}
TAXONOMY = {
    "removal": "除去：把对方场上/墓地/手卡一张卡破坏/除外/弹回/解放",
    "gy_banish": "墓地除外：把对方墓地卡除外，阻止墓地资源再用",
    "field_negate": "擦：只把场上某张卡的效果无效（卡仍在场）",
    "activation_negate": "康：把一次发动/效果无效（单次发动/效果无效）",
    "hard_vs_soft": {
        "hard": "发动无效/解放除外类，阻断该次动作且资源不按原效果进墓",
        "soft": "仅效果无效（灰流丽/效遮/泡影）或结算后除去（仍进墓/仍触发）",
    },
    "counting": "两张卡只送墓一张 = 1 次阻抗；按实际被无效/被除去次数计",
    "separate": "削手(hand rip)、lock(封锁)、protection、resilience、grind、"
                "extra resource、special win、FTK 单独记录，不并入阻抗总数",
    "accounting": "计入 HOPT、共享 cost/素材、时点、互斥效果、对手条件；"
                  "不把所有效果文本求和",
}

_ROLE_PAT = [
    ("activation_negate", re.compile("(发动无效|发动无效化|那个发动无效)")),
    ("field_negate", re.compile("(效果无效|效果变为无效)")),
    ("gy_banish", re.compile("(对方墓地|墓地.*除外|除外.*墓地)")),
    ("removal", re.compile("(破坏|除外|回到手卡|回到卡组|解放)")),
    ("hand_rip", re.compile("(对方手卡|随机选.*手卡|手卡全部)")),
    ("lock", re.compile("(不能发动|不能特殊召唤|不能召唤|不能攻击)")),
    ("protection", re.compile("(不会被破坏|不受.*影响|不被效果破坏)")),
    ("negate_attack", re.compile("(攻击无效|攻击力变成0)")),
]


def classify_text(cid):
    desc = (C.meta(int(cid)).get("desc") or "")
    name = C.meta(int(cid)).get("name") or str(cid)
    roles = [k for k, rx in _ROLE_PAT if rx.search(desc)]
    tp = C.type_bits(int(cid))
    if tp & C.TYPE_MONSTER and "手卡" in desc and "发动" in desc:
        roles.append("hand_usable")
    if "抽" in desc and ("对方" in desc or "自己" in desc):
        roles.append("draw_effect")
    return {"cid": int(cid), "name": name, "roles": sorted(set(roles))}


def _has(res, kind, code=None):
    for e in res.get("events") or ():
        if e.get("kind") == kind and (code is None or e.get("code") == code):
            return True
    return False


def _probe(name, title, deck, hand, script, checks_fn, **kw):
    pre = kw.pop("preloaded", None)
    res, rec = RC.run_spec(name, title, title, RC.make_deck(deck), hand,
                           script, checks_fn, title,
                           classification=["handtrap", "interference"], **kw)
    return {"name": name, "engine_verification": rec.get("engine_verification"),
            "checks": rec.get("checks"), "ok": rec.get("ok"),
            "unused_script": rec.get("unused_script"),
            "events": [(e.get("kind"), e.get("code"))
                       for e in (rec.get("events_brief") or ())][:20],
            "preloaded": pre}


def probes():
    out = {}
    def ck_ash(res, rec):
        return {
            "chain_disabled": _has(res, "chain_disabled"),
            "foolish_in_grave": _has(res, "move", 81439173),
            "target_not_sent": not _has(res, "move", 30328508),
            "ash_sent_to_grave": _has(res, "move", 14558127),
        }
    out["ash_on_foolish"] = _probe(
        "r259_ht_ash_foolish",
        "灰流丽 negates effect of 愚蠢的埋葬",
        [81439173, 30328508, 4939890, 32807846, 40044918],
        [81439173, 32807846] + [BE] * 3,
        [{"name": "SELECT_IDLECMD", "player": 0,
          "prefix": "activate:c81439173"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c14558127"}],
        ck_ash, opp_hand=[14558127] + [BE] * 4, opp_deck=[BE] * 40,
        max_prompts=10)

    def ck_g(res, rec):
        return {
            "chain_activate_g": _has(res, "chain_activate", 23434538),
            "self_spsummoned": _has(res, "spsummoned"),
            "opp_drew": any(e.get("kind") == "draw" and e.get("player") == 1
                            for e in res.get("events") or ()),
        }
    out["maxx_c_self_special"] = _probe(
        "r259_ht_maxx_c_spsummon",
        "增殖的G draws after our special summon",
        [27182739, 9742784], [27182739, 9742784] + [BE] * 3,
        [{"name": "SELECT_IDLECMD", "player": 0,
          "prefix": "activate:c27182739"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c23434538"}],
        ck_g, opp_hand=[23434538] + [BE] * 4, opp_deck=[BE] * 40,
        max_prompts=12)

    def ck_negate(res, rec):
        return {
            "chain_disabled": _has(res, "chain_disabled"),
            "search_not_resolved": not any(
                e.get("kind") == "move" and e.get("to", {}).get("location") == 2
                for e in res.get("events") or ()
                if e.get("code") == 9396662),
            "monster_effect_activated": _has(res, "chain_activate", 70703416),
        }
    common_script = [
        {"name": "SELECT_IDLECMD", "player": 0, "prefix": "summon:c70703416"},
        {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
        {"name": "SELECT_CHAIN", "player": 0, "prefix": "no_chain"},
        {"name": "SELECT_CHAIN", "player": 1, "prefix": "no_chain"},
        {"name": "SELECT_CHAIN", "player": 0, "prefix": "no_chain"},
        {"name": "SELECT_CHAIN", "player": 1, "prefix": "no_chain"},
        {"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c70703416"}]
    out["veiler_on_field"] = _probe(
        "r259_ht_veiler_field",
        "效果遮蒙者 negates field monster effect",
        [70703416, 9396662, 4939890], [70703416] + [BE] * 4,
        common_script + [
            {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c97268402"},
            {"name": "SELECT_CARD", "player": 1, "prefix": "select:c70703416"}],
        ck_negate, opp_hand=[97268402] + [BE] * 4, opp_deck=[BE] * 40,
        max_prompts=18)
    out["imperm_on_field"] = _probe(
        "r259_ht_imperm_field",
        "无限泡影 (preloaded set) negates field monster effect",
        [70703416, 9396662, 4939890], [70703416] + [BE] * 4,
        common_script + [
            {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c10045474"},
            {"name": "SELECT_CARD", "player": 1, "prefix": "select:c70703416"}],
        ck_negate, opp_szone=[{"code": 10045474, "position": 8, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40, max_prompts=18,
        preloaded="opp 无限泡影 set on field")
    out["droll_untested"] = {
        "name": "小丑与锁鸟", "tested": False,
        "reason": "triggers after a search resolves; needs a two-step scripted "
                  "probe not implemented this round; classified by text only"}
    out["nibiru_untested"] = {
        "name": "原始生命态 尼比鲁", "tested": False,
        "reason": "requires 5 own summons in one turn; no scripted probe this "
                  "round; classified by text only"}
    return out


def deck_interference(name):
    """Text-based interference/interaction audit of a generated deck."""
    base = P.DECKS / name
    rec = P.read_json(base.with_suffix(".json"))
    main = [int(c) for c in rec["deck"]["main"]]
    rows, summary = [], {}
    for cid in sorted(set(main)):
        row = classify_text(cid)
        row["count"] = main.count(cid)
        rows.append(row)
        for role in row["roles"]:
            summary[role] = summary.get(role, 0) + row["count"]
    traps = {cid: classify_text(cid) for cid in HANDTRAPS_7.values()}
    return {"deck": name, "card_roles": rows, "summary": summary,
            "handtraps_7": traps,
            "human_15_config": HUMAN_15,
            "human_15_note": "人类操作环境配置，不进入构建器公式",
            "taxonomy": TAXONOMY,
            "counted_single_send_note": "两张卡只送墓一张按 1 次阻抗计"}


def run_all(names=("d2_zhanji_maru", "d3_icebarrier_kagami",
                   "d4_mixed200_free", "d5_cross_theme")):
    P.ensure(P.OUT / "experiments")
    out = {"probes": probes(),
           "decks": [deck_interference(n) for n in names if
                     (P.DECKS / (n + ".json")).exists()]}
    P.write_json(P.OUT / "experiments" / "interference.json", out)
    print("INTERF probes:", {k: v.get("engine_verification")
                             for k, v in out["probes"].items()
                             if "engine_verification" in v}, flush=True)
    return out
