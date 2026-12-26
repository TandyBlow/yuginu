"""Card identity audit and R25.11.1 mislabel corrections (R25.11.2)."""
import sqlite3
import zipfile
from pathlib import Path

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import paths as P

CARD_DB = P.V2.parents[1] / "cards.cdb"
SCRIPT_ZIP = Path("D:/software/MDPro3/Data/script.zip")
V2_DB = P.V2.parents[1] / "script_model/_out/v2.sqlite3"


def _cdb_rows():
    con = sqlite3.connect(f"file:{CARD_DB}?mode=ro", uri=True)
    try:
        rows = {}
        for cid in list(K.COMPONENTS) + list(K.EXTRA_BASE):
            r = con.execute(
                "select d.id,d.type,d.race,d.attribute,d.level,d.atk,d.def,"
                "t.name,t.desc from datas d join texts t on t.id=d.id "
                "where d.id=?", (cid,)).fetchone()
            if r:
                rows[str(cid)] = {
                    "cid": int(r[0]), "type": int(r[1]), "race": int(r[2]),
                    "attribute": int(r[3]), "level": int(r[4] or 0),
                    "atk": int(r[5] or 0), "def": int(r[6] or 0),
                    "name": r[7], "desc": r[8] or ""}
        return rows
    finally:
        con.close()


def _lua_texts(cids):
    out = {}
    if not SCRIPT_ZIP.exists():
        return out
    with zipfile.ZipFile(SCRIPT_ZIP) as z:
        for name in z.namelist():
            base = name.rsplit("/", 1)[-1]
            if base.startswith("c") and base.endswith(".lua"):
                stem = base[1:-4]
                if stem.isdigit() and int(stem) in set(int(c) for c in cids):
                    out[int(stem)] = z.read(name).decode("utf-8", "ignore")
    return out


def _v2_scripts(cids):
    out = {}
    if not V2_DB.exists():
        return out
    con = sqlite3.connect(f"file:{V2_DB}?mode=ro", uri=True)
    try:
        for n in cids:
            row = con.execute(
                "select path,status from v2_script where path=?",
                ("script/c%d.lua" % int(n),)).fetchone()
            out[str(n)] = {"path": row[0], "status": row[1]} if row else None
    finally:
        con.close()
    return out


def _identity_checks(rows, lua):
    c = {int(k): v for k, v in rows.items()}
    checks = []
    expect_names = {60764609: "刻印群魔的刻魔锻冶师", 98567237: "刻魔的咏圣",
                    97651498: "魔轰神 路里", 28803166: "红泪之魔 落泪",
                    2463794: "刻魔的镇魂棺", 49867899: "刻魔的大圣棺",
                    46640168: "刻魔 落泪之日", 82135803: "刻魔 震怒之日",
                    11464648: "刻魔 赫赫君王",
                    79559912: "DDD 怒涛大王 决策凯撒"}
    for cid, name in expect_names.items():
        checks.append({"check": "name_%d" % cid, "ok": cid in c and
                       c[cid]["name"] == name, "actual": c.get(cid, {}).get(
                           "name")})
    d = c.get(82135803, {})
    d_head = (d.get("desc") or "").split("。")[0]
    checks.append({"check": "desirae_fusion_material_text",
                   "ok": "刻印群魔的刻魔锻冶师" in d_head and
                   "光属性" in d_head and "×2" in d_head,
                   "desc_head": d_head[:80]})
    lua_d = lua.get(82135803, "")
    checks.append({"check": "desirae_lua_disable_effect",
                   "ok": "CATEGORY_DISABLE" in lua_d and
                   "GetEquipGroup" in lua_d and "IsLinkAbove(1)" in lua_d})
    checks.append({"check": "desirae_lua_not_rextremende_kind",
                   "ok": "CATEGORY_TOGRAVE" in lua_d and
                   "EFFECT_IMMUNE_EFFECT" not in lua_d})
    r = c.get(11464648, {})
    checks.append({"check": "rextremende_fusion_material_text",
                   "ok": "「刻魔」融合怪兽" in r.get("desc", "") and
                   "融合·连接怪兽" in r.get("desc", "")})
    lua_r = lua.get(11464648, "")
    checks.append({"check": "rextremende_lua_immune_and_mill",
                   "ok": "EFFECT_IMMUNE_EFFECT" in lua_r and
                   "CATEGORY_TOGRAVE" in lua_r and "IsFusionSetCard(0x1b0)"
                   in lua_r})
    checks.append({"check": "rextremende_lua_no_disable",
                   "ok": "CATEGORY_DISABLE" not in lua_r})
    x = c.get(79559912, {})
    checks.append({"check": "caesar_xyz_level6_fiend",
                   "ok": x.get("type", 0) & 0x800000 and
                   x.get("level") == 6 and x.get("race") == 8})
    return checks


def run():
    P.utf8_stdio()
    P.ensure()
    rows = _cdb_rows()
    lua = _lua_texts(list(K.COMPONENTS) + list(K.EXTRA_BASE))
    checks = _identity_checks(rows, lua)
    v2 = _v2_scripts(list(K.COMPONENTS) + list(K.EXTRA_BASE))
    out = {
        "cards": rows,
        "checks": checks,
        "all_ok": all(c["ok"] for c in checks),
        "v2_script_rows": v2,
        "mapping": {
            "82135803": "刻魔 震怒之日 / Fiendsmith's Desirae: negate up to "
                        "equipped link-monster link-rating face-up cards, "
                        "once per turn",
            "11464648": "刻魔 赫赫君王 / Fiendsmith's Rextremende: fusion "
                        "mill, equip-granted immunity, grave recycle",
            "mislabel_in_r25111": "r25111 goal name goal_desirae_equip and "
                                  "H3/H4/H5*desirae* labels applied to "
                                  "11464648; extra_pool lacked 82135803."}}
    P.write_json("identity_audit.json", out)
    return out


if __name__ == "__main__":
    r = run()
    print("identity all_ok:", r["all_ok"])
    for c in r["checks"]:
        if not c["ok"]:
            print("FAIL", c)
