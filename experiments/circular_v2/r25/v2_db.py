"""Read-only access to cards.cdb, V2 script DB and raw Lua scripts."""
import json
import sqlite3
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CARD_DB = ROOT / "cards.cdb"
V2_DB = ROOT / "script_model/_out/v2.sqlite3"
SCRIPT_ZIP = Path("D:/software/MDPro3/Data/script.zip")
OVERLAY_DIR = ROOT / "experiments/circular_v2/r6_data/scripts"

# cards.cdb type bits
T_MONSTER = 0x1
T_SPELL = 0x2
T_TRAP = 0x4
T_EFFECT = 0x20
T_FUSION = 0x40
T_SYNCHRO = 0x2000
T_XYZ = 0x800000
T_LINK = 0x4000000


def _connect(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def load_meta():
    db = _connect(CARD_DB)
    try:
        types = dict(db.execute("select id,type from datas"))
        names = dict(db.execute("select id,name from texts"))
    finally:
        db.close()
    out = {}
    for cid, typ in types.items():
        t = int(typ or 0)
        out[int(cid)] = {
            "id": int(cid), "name": names.get(cid, str(cid)), "type": t,
            "monster": bool(t & T_MONSTER), "spell": bool(t & T_SPELL),
            "trap": bool(t & T_TRAP), "effect": bool(t & T_EFFECT),
            "fusion": bool(t & T_FUSION), "synchro": bool(t & T_SYNCHRO),
            "xyz": bool(t & T_XYZ), "link": bool(t & T_LINK),
        }
    return out


def iter_v2():
    db = _connect(V2_DB)
    try:
        for path, status, blob in db.execute(
                "select path,status,json from v2_script order by path"):
            cid = 0
            base = str(path).rsplit("/", 1)[-1]
            if base.startswith("c") and base[1:-4].isdigit():
                cid = int(base[1:-4])
            yield {"path": path, "status": status, "card_id": cid,
                   "doc": json.loads(blob)}
    finally:
        db.close()


def raw_lua_map():
    """card_id -> raw Lua text for overlay scripts and base script.zip."""
    out = {}
    if OVERLAY_DIR.exists():
        for p in sorted(OVERLAY_DIR.glob("c*.lua")):
            stem = p.stem
            if stem[1:].isdigit():
                out[int(stem[1:])] = p.read_bytes().decode("utf-8", "ignore")
    if SCRIPT_ZIP.exists():
        with zipfile.ZipFile(SCRIPT_ZIP) as z:
            for name in z.namelist():
                base = name.rsplit("/", 1)[-1]
                if base.startswith("c") and base.endswith(".lua") \
                        and base[1:-4].isdigit():
                    cid = int(base[1:-4])
                    if cid not in out:
                        out[cid] = z.read(name).decode("utf-8", "ignore")
    return out


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                    encoding="utf-8")
    return path
