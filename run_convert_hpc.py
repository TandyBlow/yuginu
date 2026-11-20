# -*- coding: utf-8 -*-
"""run_convert_hpc — ③全池 V2 转换的 HPC 入口（免密 ssh，密码不落盘）。

流程（与 ① 规范同构：只在 ~/semcov 操作、相对路径、tar 排除 docs/_out）：
  python run_convert_hpc.py          # 打包→上传→冒烟→提交 sbatch→轮询→回传
产物回传：v2.sqlite3 → script_model/_out/v2.hpc.sqlite3；
          build.md / smconv_<job>.out → script_model/docs/convert/hpc/
前置：~/.ssh 免密钥已装（ssh t330034047@hpc.bnbu.edu.cn 直连可用）。
"""
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HOST = "t330034047@hpc.bnbu.edu.cn"
SEMCOV = "semcov"
ROOT = Path(__file__).resolve().parent
PKG = ROOT / "sm_code3.tgz"
JOB_OUT_DIR = ROOT / "script_model" / "docs" / "convert" / "hpc"


def sh(cmd, timeout=120, check=True):
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", HOST, cmd],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    if check and r.returncode != 0:
        raise SystemExit(f"ssh 失败: {cmd}\n{r.stderr}")
    if r.stdout.strip():
        print(r.stdout.strip()[-2000:])
    return r.stdout


def scp_up(local, remote):
    r = subprocess.run(["scp", "-o", "BatchMode=yes", str(local),
                        f"{HOST}:{remote}"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"scp 上传失败: {r.stderr}")


def scp_down(remote, local):
    r = subprocess.run(["scp", "-o", "BatchMode=yes", f"{HOST}:{remote}",
                        str(local)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"scp 下载失败: {r.stderr}")


def pack():
    files = ["cli.py", "store.py", "__init__.py"]
    with tarfile.open(PKG, "w:gz") as tar:
        for f in files:
            tar.add(ROOT / "script_model" / f, arcname=f"script_model/{f}")
        for sub in ("convert", "format", "lua", "inventory"):
            _add_dir(tar, ROOT / "script_model" / sub,
                     f"script_model/{sub}")
    print(f"打包 {PKG.name}: {PKG.stat().st_size // 1024}KB")


def _add_dir(tar, path, arc):
    for p in sorted(path.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and "_out" not in p.parts:
            tar.add(p, arcname=str(p.relative_to(ROOT)))


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=48,
                    help="并行核数；队列 48 核资源紧张时可降（如 16）")
    workers = ap.parse_args().workers
    pack()
    print("== 上传代码与 sbatch ==")
    scp_up(PKG, f"{SEMCOV}/sm_code3.tgz")
    sb = ROOT / "smconv.sbatch"
    sb.write_text(f"""#!/bin/bash
#SBATCH --job-name=smconv
#SBATCH --partition=cpu
#SBATCH --cpus-per-task={workers}
#SBATCH --time=00:20:00
#SBATCH --mem=32G
#SBATCH --output=smconv_%j.out
cd ~/semcov
~/miniconda3/bin/python -X utf8 -m script_model.cli convert --zip script.zip --db script_model/_out/v2.sqlite3 --workers {workers}
~/miniconda3/bin/python -X utf8 -m script_model.cli convert-report --zip script.zip --db script_model/_out/v2.sqlite3
""", encoding="utf-8", newline="\n")
    scp_up(sb, f"{SEMCOV}/smconv.sbatch")
    print("== 解包 + 冒烟 ==")
    sh("~/miniconda3/bin/python -m pip install -q jsonschema")
    sh(f"cd ~/{SEMCOV} && for d in convert format lua inventory; do "
       "rm -rf script_model/$d; done && tar xzf sm_code3.tgz && "
       "~/miniconda3/bin/python -X utf8 -c "
       "\"from script_model.convert.build import run_build; print('smoke ok')\"")
    print("== 提交作业 ==")
    out = sh(f"cd ~/{SEMCOV} && sbatch smconv.sbatch")
    job = out.strip().split()[-1]
    print(f"job={job}")
    print("== 轮询 ==")
    done_flag = False
    for _ in range(60):
        time.sleep(10)
        st = sh(f"squeue -j {job} -h -o %T", check=False).strip()
        if not st:
            done_flag = True
            break
        print(f"  {st}")
    if not done_flag:
        raise SystemExit(f"作业 {job} 超时未结束，拒绝回传（防旧产物误导）")
    out_log = sh(f"cd ~/{SEMCOV} && cat smconv_{job}.out")
    if "convert done" not in out_log or "'fail': 0" not in out_log:
        raise SystemExit(f"作业 {job} 输出缺 convert done 或存在失败，拒绝回传")
    if "convert-report done" not in out_log:
        raise SystemExit(f"作业 {job} 的 convert-report 未成功，拒绝回传")
    print("== 回传产物 ==")
    JOB_OUT_DIR.mkdir(parents=True, exist_ok=True)
    scp_down(f"{SEMCOV}/script_model/_out/v2.sqlite3",
             ROOT / "script_model" / "_out" / "v2.hpc.sqlite3")
    import sqlite3
    db = sqlite3.connect(ROOT / "script_model" / "_out" / "v2.hpc.sqlite3")
    if db.execute("SELECT value FROM meta WHERE key='build_complete'"
                  ).fetchone()[0] != "1":
        raise SystemExit("回传库 build_complete=0，拒绝")
    import json as _j
    for p, js in db.execute("SELECT path,json FROM v2_script WHERE"
                            " json IS NOT NULL ORDER BY RANDOM() LIMIT 50"):
        d = _j.loads(js)
        assert d.get("source", {}).get("zip_sha256"), f"{p} 缺 zip_sha256"
    scp_down(f"{SEMCOV}/script_model/docs/convert/build.md",
             JOB_OUT_DIR / "build.md")
    scp_down(f"{SEMCOV}/smconv_{job}.out", JOB_OUT_DIR / f"smconv_{job}.out")
    print("done：v2.hpc.sqlite3 + docs/convert/hpc/ 已回传")


if __name__ == "__main__":
    main()
