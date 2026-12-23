"""Build/update the R12 full-pool effect relation index (SQLite cache)."""
import argparse
import json
import re
import sqlite3
import time
from pathlib import Path

from . import common
from . import v2_ast as A
from .extract_v2 import extract_card, load_constants
from .index_atoms import _atom_name, flatten_atoms, _extract_with_doc

EXTRACTOR_VERSION = "r12-v2-1"
CARD_RE = re.compile(r"script/c(\d+)\.lua$")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS card(card_id INTEGER PRIMARY KEY, sha TEXT,
  status TEXT, json TEXT);
CREATE TABLE IF NOT EXISTS provision(card_id INTEGER, effect_id TEXT,
  kind TEXT, name TEXT, direction TEXT, json TEXT);
CREATE TABLE IF NOT EXISTS requirement(card_id INTEGER, effect_id TEXT,
  kind TEXT, name TEXT, direction TEXT, json TEXT);
CREATE INDEX IF NOT EXISTS idx_prov ON provision(kind, name);
CREATE INDEX IF NOT EXISTS idx_req ON requirement(kind, name);
CREATE INDEX IF NOT EXISTS idx_prov_card ON provision(card_id);
CREATE INDEX IF NOT EXISTS idx_req_card ON requirement(card_id);
"""


def default_index_path(source="v2"):
    return common.CACHE / f"index_{source}.sqlite3"


def connect_index(path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.executescript(_SCHEMA)
    return conn


def _meta(conn, key, default=None):
    row = conn.execute("select value from meta where key=?", (key,)).fetchone()
    return row[0] if row else default


def _set_meta(conn, key, value):
    conn.execute("insert or replace into meta values(?,?)",
                 (key, str(value)))


def build(source="v2", db_path=None, out=None, cards=None, limit=None,
          force=False, progress=1000, quiet=False):
    """Create/update index; returns dict stats."""
    db_path = Path(db_path or default_index_path(source))
    idx = connect_index(db_path)
    if force:
        idx.executescript("delete from card; delete from provision;"
                          "delete from requirement;")
        idx.commit()
    t0 = time.perf_counter()
    if source != "v2":
        raise ValueError("source extractor not implemented: " + source)
    v2 = common.connect_v2()
    v2_meta = common.v2_build_meta(v2)
    zip_hash = v2_meta.get("build_zip_hash", "")
    if _meta(idx, "build_zip_hash") not in (None, zip_hash):
        idx.executescript("delete from card; delete from provision;"
                          "delete from requirement;")
    _set_meta(idx, "source", source)
    _set_meta(idx, "extractor_version", EXTRACTOR_VERSION)
    _set_meta(idx, "build_zip_hash", zip_hash)
    idx.commit()
    rows = v2.execute(
        "select path,sha256,status,json from v2_script "
        "where kind='card' order by path").fetchall()
    if cards:
        want = {int(c) for c in cards}
        rows = [r for r in rows
                if int(CARD_RE.search(r[0]).group(1)) in want]
    if limit:
        rows = rows[:int(limit)]
    libs = A.load_libs(v2)
    consts = load_constants(v2)
    existing = {int(c): s for c, s in idx.execute("select card_id,sha from card")}
    done = skipped = errors = 0
    natoms = nreq = nprov = 0
    for i, (path, sha, status, blob) in enumerate(rows):
        m = CARD_RE.search(path)
        if not m:
            continue
        cid = int(m.group(1))
        if existing.get(cid) == sha:
            skipped += 1
            continue
        try:
            doc = json.loads(blob)
            card = _extract_with_doc(v2, cid, doc, libs, consts, status, sha)
        except Exception as exc:
            errors += 1
            card = {"card_id": cid, "error": f"{type(exc).__name__}: {exc}",
                    "effects": [], "meta": common.card_meta(cid),
                    "path": path, "v2_status": status, "v2_sha256": sha}
        idx.execute("insert or replace into card values(?,?,?,?)",
                    (cid, sha, card.get("v2_status", status),
                     json.dumps(card, ensure_ascii=False, default=str)))
        idx.execute("delete from provision where card_id=?", (cid,))
        idx.execute("delete from requirement where card_id=?", (cid,))
        prov_rows, req_rows = [], []
        for direction, eid, kind, name, atom in flatten_atoms(card):
            blob_atom = json.dumps(atom, ensure_ascii=False, default=str)
            if direction == "provision":
                prov_rows.append((cid, eid, kind, name, direction, blob_atom))
                nprov += 1
            else:
                req_rows.append((cid, eid, kind, name, direction, blob_atom))
                nreq += 1
        idx.executemany("insert into provision values(?,?,?,?,?,?)", prov_rows)
        idx.executemany("insert into requirement values(?,?,?,?,?,?)", req_rows)
        done += 1
        natoms += len(prov_rows) + len(req_rows)
        if progress and done % progress == 0:
            idx.commit()
            if not quiet:
                print(f"index {source}: {i + 1}/{len(rows)} "
                      f"new={done} skip={skipped} err={errors}",
                      flush=True)
    elapsed = round(time.perf_counter() - t0, 2)
    counts = {
        "rows": len(rows), "updated": done, "skipped": skipped,
        "errors": errors, "provisions": nprov, "requirements": nreq,
    }
    _set_meta(idx, "counts_json", json.dumps(counts))
    _set_meta(idx, "elapsed_sec", elapsed)
    idx.commit()
    total_c = idx.execute("select count(*) from card").fetchone()[0]
    total_p = idx.execute("select count(*) from provision").fetchone()[0]
    total_r = idx.execute("select count(*) from requirement").fetchone()[0]
    idx.close()
    v2.close()
    stats = {"source": source, "index": str(db_path), "elapsed_sec": elapsed,
             **counts, "total_cards": total_c, "total_provisions": total_p,
             "total_requirements": total_r}
    if out:
        common.write_json(out, stats)
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build R12 full-pool index")
    ap.add_argument("--source", default="v2", choices=["v2"])
    ap.add_argument("--db", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--cards", default=None, help="comma-separated ids")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    cards = [int(x) for x in a.cards.split(",")] if a.cards else None
    stats = build(a.source, a.db, a.out, cards, a.limit, a.force)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
