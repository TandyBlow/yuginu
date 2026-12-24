# R17 native ocgcore build inputs

Upstream: `https://github.com/Fluorohydride/ygopro-core` commit
`2032a6a02596258a55408bb28d0446deef034295` (2026-02-10), MIT license
(see upstream `LICENSE`). Lua is 5.4.6 from `https://www.lua.org/ftp/lua-5.4.6.tar.gz`.

This directory contains only source patches/inputs; binaries and build trees
stay in local gitignored `experiments/circular_v2/r17/_vendor/`.

## Files

- `patched/`: arena-enabled replacements for upstream files:
  `mem.cpp`, `mtrandom.h`, `ocgapi.cpp`, `ocgapi.h`, `lua/src/lauxlib.c`
  plus new `r17_arena.h`, `r17_arena.cpp`, `r17_state.cpp`.
- `patches/arena.patch`: unified diff of the same changes against upstream.
- `lua_premake5.lua`: Lua static-lib premake project (C++ compile, excludes
  `lua.c`/`luac.c`/`linit.c`/`onelua.c`, matching MDPro3 build config).
- `build_engine.py`: downloads upstream + Lua into a work dir, applies
  `patched/`, runs premake5 (vs2022) and MSBuild Release x64, copies the DLL to
  the variant's separate local output directory.
- `compare_dll.py`: compares installed MDPro3 DLL vs a candidate DLL on R16 cases.

## Build

```bat
python experiments\circular_v2\r17\native\build_engine.py --variant base
python experiments\circular_v2\r17\native\build_engine.py --variant arena
```

Requires Visual Studio 2022 C++ build tools (`msbuild` + `vcvars64.bat`).
Premake 5 beta 8 is taken from `--premake`, `PREMAKE5`, the local `_vendor`
copy, `PATH`, or downloaded from the premake-core release.

Outputs:
- baseline (unmodified upstream): `r17/_vendor/ocgcore-base/build/bin/x64/Release/ocgcore.dll`
- arena (patched): `r17/_vendor/ocgcore-arena/build/bin/x64/Release/ocgcore.dll`

Select the arena DLL with `YUGINU_R17_ARENA_DLL` or `arena_dll=` on the
`create_engine` / `search_spec` APIs; `backend="replay"` (default R16
behavior) always uses the local MDPro3 `ocgcore.dll`. The installed MDPro3
DLL is never modified or replaced.

## Arena C API (added exports)

- `create_duel_arena(seed, arena_id)` / `r17_arena_create/destroy/push/restore/pop/pop_to/depth/reset/stats/self_check/poisoned`
- `duel_lua_gc(duel, enable)`
- `duel_query_state(duel, buf, max_len)` (136-byte digest)
- `duel_query_state_mask(...)`, `duel_probe_units(...)`, `duel_call_snap2(...)` diagnostics

Allocation is routed through a per-duel arena for C++ `new`/`delete` and Lua
allocations (`luaL_newstate` hook); checkpoints store arena metadata and dirty
pages via `VirtualAlloc` + `MEM_WRITE_WATCH` with a mirror/undo log.
