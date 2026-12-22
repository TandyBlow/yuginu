"""Probe ocgcore exports, persistent-core reuse, and state-copy feasibility."""
import ctypes as C
import hashlib
import time

from script_model.engine.corpus import Corpus
from script_model.engine.ffi import Core
from ..native_duel import find_root
from ..native_protocol import decode, PROMPT_TYPES
from ..scenarios import make_scenario, setup_lua


def dll_exports(dll_path):
    try:
        import pefile
        pe = pefile.PE(str(dll_path))
        return [s.name.decode() if s.name else f"ord:{s.ordinal}"
                for s in pe.DIRECTORY_ENTRY_EXPORT.symbols]
    except Exception as exc:
        return [f"export scan failed: {exc}"]


def _root_once(core, corpus, spec, seed=7):
    setup = setup_lua(spec)

    def loader(path):
        path = path.replace("\\", "/").removeprefix("./")
        return setup if path == "sm_setup.lua" else corpus.load(path, "lua")

    loader_ref = loader

    class L:
        def __call__(self, p):
            return loader_ref(p)

    l = L()
    core.loader = l
    core.logs, core.errors, core.buffers = [], [], []
    if core.duel:
        t0 = time.perf_counter()
        core.dll.end_duel(core.duel)
        end_ms = (time.perf_counter() - t0) * 1000
        core.duel = None
    else:
        end_ms = 0.0
    t0 = time.perf_counter()
    core.create(seed)
    create_ms = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    core.load("sm_setup.lua")
    load_ms = (time.perf_counter() - t0) * 1000
    core.dll.start_duel(core.duel, 5 << 16)
    t0 = time.perf_counter()
    prompt_raw, n_msgs = None, 0
    for _ in range(500):
        res = core.dll.process(core.duel)
        buf = C.create_string_buffer(131072)
        size = core.dll.get_message(core.duel, buf)
        raw = bytes(buf[:size])
        if raw:
            msgs = decode(raw)
            n_msgs += len(msgs)
            pm = next((m for m in msgs if m["type"] in PROMPT_TYPES), None)
            if pm:
                prompt_raw = pm["raw"].hex()
                break
        if res & 0x20000000:
            break
    adv_ms = (time.perf_counter() - t0) * 1000
    return {"prompt_raw_sha256": hashlib.sha256(prompt_raw.encode()).hexdigest()
            if prompt_raw else None,
            "messages": n_msgs, "errors": list(core.errors),
            "create_ms": round(create_ms, 3), "load_setup_ms": round(load_ms, 3),
            "end_ms": round(end_ms, 3), "advance_ms": round(adv_ms, 3)}


def persistent_core_probe(root=None, reps=3):
    root = root or find_root()
    corpus = Corpus(root=root)
    spec = make_scenario()
    dll = corpus.dll
    local_dll_sha = corpus.hashes[str(dll)]
    out = {"dll": str(dll), "exports": dll_exports(dll)}
    try:
        fresh = []
        for _ in range(reps):
            core = Core(dll, corpus.cdb, lambda p: corpus.load(p, "lua"))
            try:
                r = _root_once(core, corpus, spec)
                r["mode"] = "fresh"
                fresh.append(r)
            finally:
                core.close()
        core = Core(dll, corpus.cdb, lambda p: corpus.load(p, "lua"))
        reused = []
        try:
            for _ in range(reps):
                r = _root_once(core, corpus, spec)
                r["mode"] = "reused"
                reused.append(r)
        finally:
            core.close()
        out.update({
            "fresh": fresh, "reused": reused,
            "same_prompt_across_runs": len({r["prompt_raw_sha256"] for r in fresh + reused}) == 1,
            "same_errors": all(not r["errors"] for r in fresh + reused),
            "has_save_restore_export": any(
                k in e.lower() for e in out["exports"]
                for k in ("save", "restore", "clone", "serialize")),
        })
    finally:
        corpus.close()
    out["source_info"] = {
        "upstream_repo": "https://github.com/Fluorohydride/ygopro-core",
        "upstream_branch": "master",
        "upstream_commit_checked": "2ba354e0741739576b3a87d6cb69ae4599f8389b",
        "license": "MIT",
        "local_dll_sha256": local_dll_sha,
        "local_pdb_path": r"D:\Program\Github\ygopro\build\windows\build\bin\x64\Release\ocgcore.pdb",
        "version_match": "not proven; local DLL predates inspected master and includes create_duel_v2; behavioral tests use local DLL only",
        "state_copy_obstacles": [
            "public ABI exports no save/restore/clone",
            "duel owns interpreter/lua_State, field, card/group/effect pointer graphs and RNG",
            "Lua userdata refers to C++ object pointers; memcpy would duplicate dangling references",
            "deep clone would need pointer remapping plus Lua registry/ref copying for effects and closures",
        ],
    }
    return out
