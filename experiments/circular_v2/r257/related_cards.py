"""Scan card DB text + Lua scripts for cards affecting 魔女的一击 trigger chances.

Screening is programmatic (no hand-picked list): Lua API tokens identify the
negation mechanism actually executed; text keywords are only a fallback filter.
"""
import sqlite3
import zipfile

from experiments.circular_v2.r257 import paths as P

NEG_API = ("NegateSummon", "NegateActivation", "NegateEffect",
           "NegateRelatedChain", "NegateAttack")
EXTRA = ("Disable", "Immune")
TEXT_SUMMON = ("召唤无效", "特殊召唤无效", "反转召唤无效", "召唤无效化")
TEXT_ACT = ("发动无效", "发动的无效", "效果的发动无效")
TEXT_EFFECT = ("效果无效", "效果无效化", "无效并", "无效化")
VERIFIED_CASES = {
    41420027: ["d6_summon_negated", "d6_activation_negated_spell"],
    49010598: ["d6_activation_negated_monster"],
    73642296: ["d6_yashiki_activation_negated"],
    40605147: ["d6_solemn_strike_triggers_witch"],
    23002292: ["d6_red_reboot_negates_witch"],
    14558127: ["d5_ash_vs_reinforcement", "d6_effect_negated_no_witch"],
    10045474: ["d5_impermanence_vs_mill_card"],
    67750322: ["d5_skull_meister_gy_effect"],
}


def _scan_scripts(zip_path):
    z = zipfile.ZipFile(str(zip_path))
    out, n, own = {}, 0, set()
    for name in z.namelist():
        base = name.split("/")[-1]
        if not (name.endswith(".lua") and base.startswith("c")
                and base.endswith(".lua") and base[1:-4].isdigit()):
            continue
        n += 1
        code = int(base[1:-4])
        own.add(code)
        b = z.read(name)
        hits = [t for t in NEG_API if t.encode() in b]
        ex = [t for t in EXTRA if t.encode() in b]
        word = b"Negate" in b and not hits
        if hits or ex or word:
            out[code] = {"neg": hits, "extra": ex, "word_only": word}
    z.close()
    return out, n, own


def _load_cards():
    con = sqlite3.connect(str(P.CARD_DB))
    rows = con.execute(
        "select t.id,t.name,t.desc,d.type from texts t join datas d on d.id=t.id"
    ).fetchall()
    con.close()
    return rows


def scan():
    rows = _load_cards()
    by_code = {r[0]: r for r in rows}
    scr, n_scripts, own = _scan_scripts(P.ENGINE_SCRIPT_ZIP)
    buckets = {k: [] for k in (
        "summon_negators", "activation_negators", "effect_negators",
        "effect_only_negators", "related_chain_negators",
        "attack_only_negators", "disable_immune_only",
        "trap_activation_negators", "text_invalid_no_api",
        "negate_word_no_api")}

    def desc(c):
        return by_code[c][2] or ""

    def typ(c):
        return by_code[c][3]

    for c, v in scr.items():
        neg, ex = set(v["neg"]), set(v["extra"])
        if "NegateSummon" in neg:
            buckets["summon_negators"].append(c)
        if "NegateActivation" in neg:
            buckets["activation_negators"].append(c)
        if "NegateEffect" in neg:
            buckets["effect_negators"].append(c)
            if "NegateActivation" not in neg and "NegateSummon" not in neg:
                buckets["effect_only_negators"].append(c)
        if "NegateRelatedChain" in neg:
            buckets["related_chain_negators"].append(c)
        if "NegateAttack" in neg and not (neg - {"NegateAttack"}):
            buckets["attack_only_negators"].append(c)
        if ex and not neg:
            buckets["disable_immune_only"].append(c)
        if v["word_only"]:
            buckets["negate_word_no_api"].append(c)
        if "NegateActivation" in neg and "陷阱" in desc(c) and (
                "发动无效" in desc(c) or "发动的无效" in desc(c)):
            buckets["trap_activation_negators"].append(c)
    for r in rows:
        if r[0] in scr:
            continue
        d = r[2] or ""
        if "无效" in d:
            buckets["text_invalid_no_api"].append(r[0])
    for k in buckets:
        buckets[k].sort()
    # add text+Disable/Immune only count for exclusion transparency
    text_disable_only = [r for r in rows if "无效" in (r[2] or "") and r[0] in scr
                         and scr[r[0]]["extra"] and not scr[r[0]]["neg"]]
    out = {
        "screening": {
            "sources": ["cards.cdb texts", "script.zip Lua card-named scripts"],
            "db_cards": len(rows), "lua_scripts_scanned": n_scripts,
            "filters": {
                "lua_api_tokens": list(NEG_API) + list(EXTRA),
                "text_keywords": {"summon": list(TEXT_SUMMON),
                                  "activation": list(TEXT_ACT),
                                  "effect": list(TEXT_EFFECT)},
                "trigger_rule": "魔女的一击 triggers only when the opponent "
                                "negates a summon, or negates a card/effect "
                                "activation; negation of effect only does not "
                                "trigger (verified d6_effect_negated_no_witch)",
            },
            "exclusions": {
                "attack_only_negators": "NegateAttack only (attack negation "
                                        "does not create the trigger window)",
                "disable_immune_only": "Disable/Immune only; continuous "
                                       "disable or protection, not a negation event",
                "text_invalid_no_api": "text contains 无效 but own script has no "
                                       "Negate* API token (paraphrase/protection/"
                                       "self-reference); needs manual review",
                "text_invalid_with_disable_immune": len(text_disable_only),
            },
            "potential_misses": [
                "cards without own card-named Lua script (count=%d)" % (
                    len([r for r in rows if r[0] not in own])),
                "scripts using 'Negate' word without a Negate* API token: "
                "inspect bucket negate_word_no_api",
                "NegateRelatedChain negates chain links via generic helper; "
                "whether it can negate summon/activation needs review",
                "shared/helper scripts and setcode-level logic not visible in "
                "the card's own file; text scan is the only fallback there",
            ],
        },
        "buckets": {},
    }
    for k, codes in buckets.items():
        out["buckets"][k] = {
            "count": len(codes),
            "codes": codes,
            "sample": [[c, by_code[c][1]] for c in codes[:15]],
            "engine_verified": [[c, by_code[c][1], VERIFIED_CASES[c]]
                                for c in codes if c in VERIFIED_CASES],
        }
    return out


def run_all(write=True):
    out = scan()
    if write:
        P.write_json(P.OUT / "related_cards.json", out)
    return out


if __name__ == "__main__":
    r = run_all()
    for k, v in r["buckets"].items():
        print(k, v["count"], v["sample"][:4])
    print(r["screening"]["potential_misses"])
