"""Download upstream ocgcore, apply R17 arena patch, build Release x64 DLL.

Requires Windows + Visual Studio 2022 C++ build tools (msbuild).
Outputs go to separate local dirs; no build artifacts belong in git.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

COMMIT = "2032a6a02596258a55408bb28d0446deef034295"
UPSTREAM = f"https://github.com/Fluorohydride/ygopro-core/archive/{COMMIT}.tar.gz"
LUA_URL = "https://www.lua.org/ftp/lua-5.4.6.tar.gz"
PREMAKE_URL = ("https://github.com/premake/premake-core/releases/download/"
               "v5.0.0-beta8/premake-5.0.0-beta8-windows.zip")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest):
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("download", url)
    with urllib.request.urlopen(url, timeout=120) as r, open(dest, "wb") as fh:
        shutil.copyfileobj(r, fh)
    return dest


def extract_first(tar_path, dest):
    dest = Path(dest)
    with tarfile.open(tar_path) as tf:
        members = tf.getmembers()
        tops = {Path(m.name).parts[0] for m in members if m.name}
        top = sorted(tops)[0]
        for m in members:
            if not m.name or m.name == top:
                continue
            parts = Path(m.name).parts[1:]
            if not parts:
                continue
            m.name = str(Path(*parts))
            tf.extract(m, dest, filter="data")


def find_premake(arg):
    if arg:
        return Path(arg)
    env = os.environ.get("PREMAKE5")
    if env and Path(env).exists():
        return Path(env)
    local = ROOT / "experiments/circular_v2/r17/_vendor/tools/premake/premake5.exe"
    if local.exists():
        return local
    if shutil.which("premake5"):
        return Path(shutil.which("premake5"))
    zpath = download(PREMAKE_URL, HERE / "_premake_cache/premake.zip")
    out = HERE / "_premake_cache"
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as zf:
        zf.extractall(out)
    exe = next(out.rglob("premake5.exe"), None)
    if exe is None:
        raise RuntimeError("premake5.exe not found after download")
    return exe


def find_vcvars():
    candidates = [
        Path(r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"),
        Path(r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"),
        Path(r"C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Auxiliary\Build\vcvars64.bat"),
        Path(r"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat"),
    ]
    for p in candidates:
        if p.exists():
            return p
    found = shutil.which("vcvars64.bat")
    if found:
        return Path(found)
    raise RuntimeError("vcvars64.bat not found; install Visual Studio 2022 C++ Build Tools")


def prepare_source(variant, work):
    src = work / "src"
    if not (src / "ocgapi.cpp").exists():
        if src.exists():
            shutil.rmtree(src)
        work.mkdir(parents=True, exist_ok=True)
        up = download(UPSTREAM, work / "upstream.tar.gz")
        print("extract upstream", up)
        extract_first(up, src)
        lua_tar = download(LUA_URL, work / "lua-5.4.6.tar.gz")
        lua_tmp = work / "_lua"
        if lua_tmp.exists():
            shutil.rmtree(lua_tmp)
        extract_first(lua_tar, lua_tmp)
        lua_dst = src / "lua"
        if lua_dst.exists():
            shutil.rmtree(lua_dst)
        shutil.copytree(lua_tmp / "src", lua_dst / "src")
        shutil.copyfile(HERE / "lua_premake5.lua", lua_dst / "premake5.lua")
        if variant == "arena":
            patched = HERE / "patched"
            for p in patched.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(patched)
                    if str(rel).replace("\\", "/") == "lua/premake5.lua":
                        continue
                    dst = src / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(p, dst)
        print("source prepared at", src)
    elif variant == "arena" and not (src / "r17_arena.cpp").exists():
        patched = HERE / "patched"
        for p in patched.rglob("*"):
            if p.is_file() and str(p.relative_to(patched)).replace("\\", "/") != "lua/premake5.lua":
                dst = src / p.relative_to(patched)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dst)
    shutil.copyfile(src / "LICENSE", work / "LICENSE.upstream")
    return src


def build(src, premake, jobs):
    root_dll = src / "dll.lua"
    pm_dll = src / "premake/dll.lua"
    if not root_dll.exists() and pm_dll.exists():
        shutil.copyfile(pm_dll, root_dll)
    if not root_dll.exists():
        legacy = src / "dll.lua"
        if not legacy.exists():
            raise RuntimeError("dll.lua premake script not found")
    log = src / "premake.log"
    with open(log, "w", encoding="utf-8", errors="replace") as fh:
        r = subprocess.run([str(premake), "--file=dll.lua", "--lua-dir=lua", "vs2022"],
                           cwd=src, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise RuntimeError(f"premake failed rc={r.returncode}: {log}")
    sln = src / "build/ocgcoredll.sln"
    if not sln.exists():
        raise RuntimeError(f"solution not generated: {sln}")
    vcvars = find_vcvars()
    bat = src / "_r17_build.bat"
    bat.write_text(
        "@echo off\r\n"
        f'call "{vcvars}" >nul\r\n'
        f'cd /d "{src}"\r\n'
        f'msbuild build\\ocgcoredll.sln /p:Configuration=Release /p:Platform=x64 /m:{jobs} /nologo /v:m\r\n',
        encoding="utf-8")
    r = subprocess.run(["cmd", "/c", str(bat)], cwd=src)
    if r.returncode != 0:
        raise RuntimeError(f"msbuild failed rc={r.returncode}")
    dll = src / "build/bin/x64/Release/ocgcore.dll"
    if not dll.exists():
        raise RuntimeError(f"built DLL missing: {dll}")
    return dll


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=("base", "arena"), required=True)
    ap.add_argument("--work-dir", default=str(ROOT / "experiments/circular_v2/r17/_vendor/_build"))
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--premake", default=None)
    ap.add_argument("--jobs", type=int, default=max(1, os.cpu_count() or 1))
    args = ap.parse_args(argv)
    work = Path(args.work_dir).resolve() / args.variant
    out_dir = Path(args.out_dir or (ROOT / f"experiments/circular_v2/r17/_vendor/ocgcore-{args.variant}")).resolve()
    src = prepare_source(args.variant, work)
    premake = find_premake(args.premake)
    dll = build(src, premake, args.jobs)
    dst = out_dir / "build/bin/x64/Release/ocgcore.dll"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(dll, dst)
    lic = out_dir / "LICENSE.upstream"
    shutil.copyfile(work / "LICENSE.upstream", lic)
    print("built", dst, "sha256", sha256(dst))
    return 0


if __name__ == "__main__":
    sys.exit(main())
