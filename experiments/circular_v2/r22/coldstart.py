"""Cold-start isolation guard, manifest and forbidden-read audit."""
import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from . import paths

_ACTIVE = []
_HOOK_INSTALLED = False


class ColdStartViolation(RuntimeError):
    pass


def _norm(p):
    return str(p).replace("\\", "/")


def _forbidden(rel):
    for pref in paths.FORBIDDEN_COLD_PATHS:
        if rel == pref or rel.startswith(pref + "/"):
            return True
    return False


def _allowed_engine_files():
    out = set()
    for p in (paths.CARD_DB, paths.V2_SCRIPT_DB, paths.V2_INDEX_DB,
              paths.ARENA_DLL):
        out.add(_norm(p))
        try:
            out.add(_norm(p.resolve()))
        except Exception:
            pass
    return out


def _hook(event, args):
    if not _ACTIVE or event not in ("open", "sqlite3.connect"):
        return
    guard = _ACTIVE[-1]
    raw = args[0] if args else None
    if not isinstance(raw, (str, bytes, Path)):
        return
    try:
        s = raw.decode() if isinstance(raw, bytes) else str(raw)
    except Exception:
        return
    if not s:
        return
    n = _norm(s)
    if len(guard["events"]) < 2000:
        guard["events"].append(n)
    try:
        resolved = _norm(Path(s).resolve())
    except Exception:
        resolved = n
    if resolved in guard["allowed_engine"] or n in guard["allowed_engine"]:
        guard["allowed_engine_reads"].add(resolved)
        return
    for candidate in (n, resolved):
        try:
            rel = _norm(Path(candidate).resolve().relative_to(paths.ROOT))
        except Exception:
            rel = None
        if rel and _forbidden(rel):
            guard["violations"].append({"event": event, "path": rel})
            raise ColdStartViolation(
                f"forbidden cold-start read: {rel}")
        if rel:
            guard["root_reads"].add(rel)


def install_hook():
    global _HOOK_INSTALLED
    if not _HOOK_INSTALLED:
        sys.addaudithook(_hook)
        _HOOK_INSTALLED = True


def cold_dir(deck_path):
    tag = paths.sha_file(deck_path)[:12]
    d = paths.COLD / tag
    paths.ensure(d)
    return d


@contextmanager
def guard(label="coldstart", deck_path=None, audit=True):
    """Activate cold-start read guard; records all root reads."""
    install_hook()
    g = {
        "label": label, "deck": paths.rel_path(deck_path) if deck_path else None,
        "allowed_engine": _allowed_engine_files(),
        "allowed_engine_reads": set(), "events": [], "violations": [],
        "root_reads": set(), "started": time.time(),
    }
    # pre-open allowed engine metadata outside guard
    _ACTIVE.append(g)
    try:
        yield g
    finally:
        _ACTIVE.pop()
        g["elapsed"] = time.time() - g["started"]
        g["allowed_engine_reads"] = sorted(g["allowed_engine_reads"])
        g["root_reads"] = sorted(g["root_reads"])
        g["events_n"] = len(g["events"])
        g["events"] = g["events"][:2000]
        if audit:
            guard_log = paths.ensure(paths.COLD) / "guard_log.jsonl"
            with guard_log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({k: g[k] for k in (
                    "label", "deck", "violations", "allowed_engine_reads",
                    "root_reads", "events_n", "elapsed")},
                    ensure_ascii=False, default=str) + "\n")


def snapshot_sources(deck_path):
    return paths.engine_sources()


def write_manifest(deck_path, extra=None):
    """Write cold-start manifest after a discovery/eval run."""
    d = cold_dir(deck_path)
    code_files = sorted(
        p for p in (paths.ROOT / "experiments/circular_v2/r22").glob("*.py"))
    man = {
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "deck": paths.rel_path(deck_path),
        "deck_sha256": paths.sha_file(deck_path),
        "data_sources": paths.engine_sources(),
        "forbidden_prefixes": list(paths.FORBIDDEN_COLD_PATHS),
        "code_hashes": {p.name: paths.sha_file(p) for p in code_files},
        "generic_modules": [
            "r16.decks", "r16.turns", "r16.search_core",
            "r17.backend", "r17.arena", "r18.info", "r18.ordering",
            "r18.heuristic", "r18.v2_features", "r22",
        ],
        "policy": ("inputs: YDK + cards.cdb + v2 sqlite + ocgcore; "
                   "no network at solve; no historical route/tactic reads"),
    }
    if extra:
        man.update(extra)
    paths.write_json(d / "manifest.json", man)
    return man
