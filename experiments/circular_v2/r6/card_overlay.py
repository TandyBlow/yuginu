"""Read-only CDB/script overlay for the three R6 missing cards."""
import sqlite3
from pathlib import Path

from script_model.engine.corpus import Corpus
from .core import NEW_CARD_IDS, R6_DATA, root_path, sha256_bytes, sha256_file


class OverlayCorpus(Corpus):
    """Base Corpus plus R6 overlay scripts and merged CDB in _out."""
    def __init__(self, root=None, engine=None, overlay_dir=None, cache_path=None):
        root = Path(root or root_path())
        super().__init__(root=root, **(dict(engine=engine) if engine else {}))
        self.overlay_dir = Path(overlay_dir or R6_DATA)
        self.overlay_scripts = {}
        self.overlay_meta = {}
        for path in sorted((self.overlay_dir / "scripts").glob("c*.lua")):
            key = f"script/{path.name}"
            data = path.read_bytes()
            self.overlay_scripts[key] = data
            self.overlay_meta[key] = {
                "source": "overlay_lua", "path": str(path),
                "bytes": len(data), "sha256": sha256_bytes(data)}
        self.overlay_cdb = self.overlay_dir / "cards_overlay.cdb"
        cache = Path(cache_path) if cache_path else (
            root / "_out" / "r6_data" / "cards_r6.cdb")
        self.merged_cdb = self._build_merged(cache)
        self.cdb = self.merged_cdb

    def _build_merged(self, cache):
        cache.parent.mkdir(parents=True, exist_ok=True)
        base_cdb = self.root / "cards.cdb"
        stamp = f"{sha256_file(base_cdb)}:{sha256_file(self.overlay_cdb)}"
        stamp_path = cache.with_suffix(cache.suffix + ".stamp")
        if cache.exists() and stamp_path.exists() and stamp_path.read_text() == stamp:
            return cache
        import shutil
        tmp = cache.with_suffix(cache.suffix + ".tmp")
        shutil.copyfile(base_cdb, tmp)
        src = sqlite3.connect(f"file:{self.overlay_cdb}?mode=ro", uri=True)
        dst = sqlite3.connect(tmp)
        try:
            for table in ("datas", "texts"):
                cols = [r[1] for r in src.execute(f"pragma table_info({table})")]
                rows = src.execute(f"select * from {table}").fetchall()
                if rows:
                    marks = ",".join("?" for _ in cols)
                    dst.executemany(
                        f"insert or replace into {table} ({','.join(cols)}) values ({marks})",
                        rows)
            dst.commit()
        finally:
            src.close()
            dst.close()
        tmp.replace(cache)
        stamp_path.write_text(stamp)
        return cache

    def load(self, path, mode="v2"):
        path = path.replace("\\", "/").removeprefix("./")
        if mode == "lua" and path in self.overlay_scripts:
            return self.overlay_scripts[path]
        if mode == "v2" and path in self.overlay_scripts:
            raise ValueError(f"overlay script has no V2 record: {path}")
        return super().load(path, mode)

    def overlay_script_info(self, path):
        path = path.replace("\\", "/").removeprefix("./")
        return self.overlay_meta.get(path)


def make_overlay_corpus(root=None, engine=None):
    return OverlayCorpus(root=root, engine=engine)


def overlay_card_rows(overlay_dir=None):
    overlay_dir = Path(overlay_dir or R6_DATA)
    db = sqlite3.connect(f"file:{overlay_dir / 'cards_overlay.cdb'}?mode=ro", uri=True)
    try:
        rows = {r[0]: r for r in db.execute("select * from datas")}
        names = {r[0]: r[1] for r in db.execute("select id,name from texts")}
        return rows, names
    finally:
        db.close()


def missing_core_cards(root=None):
    """Return which NEW_CARD_IDS lack data/script in the unmodified inputs."""
    root = Path(root or root_path())
    db = sqlite3.connect(f"file:{root / 'cards.cdb'}?mode=ro", uri=True)
    try:
        ids = {r[0] for r in db.execute(
            f"select id from datas where id in ({','.join('?' for _ in NEW_CARD_IDS)})",
            NEW_CARD_IDS)}
    finally:
        db.close()
    import zipfile
    zip_path = Path(self_engine_dir()) / "Data/script.zip"
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    return {
        "missing_in_base_cdb": [c for c in NEW_CARD_IDS if c not in ids],
        "missing_scripts_in_zip": [c for c in NEW_CARD_IDS
                                   if f"script/c{c}.lua" not in names],
    }


def self_engine_dir():
    return Path("D:/software/MDPro3")
