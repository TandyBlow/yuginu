"""固定同版输入：DLL/CDB/zip 哈希和 V2 来源；本后端只读原始库。"""
import hashlib
import json
from pathlib import Path
import sqlite3
import zipfile

from .emitsteps import script

ROOT = Path(__file__).resolve().parents[2]
ENGINE = Path("D:/software/MDPro3")
DLL_SHA = "8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29"
CDB_SHA = "38084ff65a34891bd7f791c3b2ca9edc8f406d68b036bbb7f4ecf8a4af6364a3"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Corpus:
    def __init__(self, root=ROOT, engine=ENGINE):
        self.root, self.engine = Path(root), Path(engine)
        self.dll = self.engine / "MDPro3_Data/Plugins/x86_64/ocgcore.dll"
        self.cdb = self.root / "cards.cdb"
        self.zip_path = self.engine / "Data/script.zip"
        self.baseline = json.loads((self.root / "script_model/docs/consume/baseline.json").read_text(encoding="utf-8"))
        expected = [(self.dll, DLL_SHA), (self.cdb, CDB_SHA),
                    (self.zip_path, self.baseline["zip_sha256"])]
        self.hashes = {str(p): sha(p) for p, _ in expected}
        for path, want in expected:
            if self.hashes[str(path)] != want:
                raise ValueError(f"同版输入哈希拒绝: {path}")
        self.zip = zipfile.ZipFile(self.zip_path)
        self.db = sqlite3.connect(f"file:{self.root / 'script_model/_out/v2.sqlite3'}?mode=ro", uri=True)
        self.cache, self.compiled, self.lua_cache = {}, {}, {}
        for path in self.baseline["libs_sha256"]:
            self.document(path)

    def document(self, path):
        if path not in self.cache:
            row = self.db.execute("select json from v2_script where path=?", (path,)).fetchone()
            if row is None:
                raise ValueError(f"V2 输入缺口: {path}")
            d = json.loads(row[0])
            actual = hashlib.sha256(self.zip.read(path)).hexdigest()
            if d.get("format_version") != "2.0" or d["source"]["sha256"] != actual:
                raise ValueError(f"V2 来源拒绝: {path}")
            self.cache[path] = d
        return self.cache[path]

    def load(self, path, mode="v2"):
        path = path.replace("\\", "/").removeprefix("./")
        if mode == "lua":
            if path not in self.lua_cache:
                self.lua_cache[path] = self.zip.read(path)
            return self.lua_cache[path]
        if path not in self.compiled:
            self.compiled[path] = script(self.document(path))
        return self.compiled[path]

    def close(self):
        self.db.close()
        self.zip.close()
