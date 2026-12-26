"""Versioned offline cache keys for R25.8 engine results."""
import hashlib
import json

from experiments.circular_v2.r258 import paths as P

VERSION_SCHEMA = "r258_cache_v1"


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _stat_sig(path):
    try:
        st = P.Path(path).stat()
    except Exception:
        return {"path": str(path), "missing": True}
    with open(path, "rb") as f:
        head = f.read(65536)
        try:
            f.seek(max(0, st.st_size - 65536))
        except Exception:
            pass
        tail = f.read(65536)
    return {"path": str(path), "size": st.st_size,
            "mtime_ns": st.st_mtime_ns,
            "head_sha": hashlib.sha256(head).hexdigest(),
            "tail_sha": hashlib.sha256(tail).hexdigest()}


def file_sha(path):
    return _sha_file(path)


def versions():
    cache_file = P.OUT / "cache" / "versions.json"
    if cache_file.exists():
        old = P.read_json(cache_file)
        if old.get("scripts_sha256") and old.get("card_db_sha256"):
            try:
                if P.Path(P.CARD_DB).stat().st_size == old.get("card_db_size"):
                    return old
            except Exception:
                pass
    doc = {
        "schema": VERSION_SCHEMA,
        "card_db_sha256": _sha_file(P.CARD_DB),
        "card_db_size": P.Path(P.CARD_DB).stat().st_size,
        "scripts_sha256": _sha_file(P.SCRIPT_ZIP) if P.SCRIPT_ZIP.exists()
        else None,
        "v2_db": _stat_sig(P.V2_DB),
    }
    P.write_json(cache_file, doc)
    return doc


def env_version(env):
    yd = P.read_ydk(P.ENV_DECKS[env])
    deck_sig = hashlib.sha256(
        json.dumps({"main": sorted(yd["main"]), "extra": sorted(yd["extra"])},
                   sort_keys=True).encode()).hexdigest()[:16]
    v = versions()
    key = hashlib.sha256(json.dumps({
        "schema": v["schema"], "cdb": v["card_db_sha256"],
        "lua": v["scripts_sha256"], "v2": v["v2_db"],
        "env": env, "deck": deck_sig,
    }, sort_keys=True).encode()).hexdigest()[:24]
    return {"key": key, "env": env, "deck_sig": deck_sig,
            "cdb": v["card_db_sha256"][:16],
            "lua": (v["scripts_sha256"] or "")[:16],
            "v2": v["v2_db"].get("head_sha", "")[:16]}
