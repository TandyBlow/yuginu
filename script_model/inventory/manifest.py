# -*- coding: utf-8 -*-
"""manifest — ①-1 版本清单：出处 + 文件哈希 + 依赖来源确认。

依赖确认规则（评审定稿）：
- 公共库"依赖版本来源确认后使用，记录出处与文件哈希"；函数签名核对仅作辅助检查。
- 本语料的公共库随 script.zip 同包附（utility.lua/procedure.lua）——来源确认成立。
- 签名辅助核对：库里定义的 aux 函数名 vs 全池脚本实际引用名，差集连同引用文件列出，
  记入①-3 依赖未确认清单（本语料实测 2 个库外函数、4 个引用脚本）。
"""
import hashlib
import re
import sqlite3
import subprocess
import time
import zipfile


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _exe_version(path):
    try:
        out = subprocess.run(
            ["powershell", "-Command",
             f"(Get-Item '{path}').VersionInfo.ProductVersion"],
            capture_output=True, text=True, timeout=30).stdout.strip()
        return out or "无版本资源"
    except Exception:
        return "查询失败"


def _cdb_count(path):
    try:
        conn = sqlite3.connect(path)
        n = conn.execute("SELECT COUNT(*) FROM datas").fetchone()[0]
        conn.close()
        return n
    except Exception:
        return -1


def _lib_defined_aux(lib_text):
    """库定义面 = 函数定义 + 字段赋值（含 =nil 初始化的状态字段协议）。"""
    funcs = set(re.findall(r"function\s+(?:Auxiliary|aux)\.(\w+)", lib_text))
    fields = set(re.findall(r"(?:Auxiliary|aux)\.(\w+)\s*=[^=]", lib_text))
    return funcs, fields


def aux_crosscheck(zip_path, agg, conn):
    """辅助签名核对：库定义（函数+字段）∪ 脚本内自定义 vs 全池 aux 引用；差集列出。

    口径：引用含调用与实参位置的 aux.X；定义含库的 function/字段赋值，以及卡片
    脚本自己挂到 aux 表的扩展（如 c2344618 的 fus_mat_hack_exmat_filter）。
    """
    t0 = time.perf_counter()
    zf = zipfile.ZipFile(zip_path)
    lib = (zf.read("script/utility.lua") + zf.read("script/procedure.lua")).decode(
        "utf-8", errors="replace")
    lib_funcs, lib_fields = _lib_defined_aux(lib)
    script_defined = set()
    used = set()
    for path, sha, enc, okf, err, stats in _iter_files(conn):
        if not stats:
            continue
        used.update(stats.get("aux", []))
        script_defined.update(stats.get("aux_defined", []))
    covered = lib_funcs | lib_fields | script_defined
    missing = sorted(used - covered)
    unconfirmed = []
    if missing:
        for path, sha, enc, okf, err, stats in _iter_files(conn):
            if not stats:
                continue
            hit = sorted(set(stats.get("aux", [])) & set(missing))
            if hit:
                unconfirmed.append((path, ",".join(hit)))
    return {"lib_funcs": len(lib_funcs), "lib_fields": len(lib_fields),
            "script_defined": len(script_defined), "used": len(used),
            "missing": missing, "unconfirmed": unconfirmed,
            "seconds": round(time.perf_counter() - t0, 2)}


def build_manifest(zip_path, cdb_path, strings_path, agg, conn, out_path):
    zf = zipfile.ZipFile(zip_path)
    luas = [i for i in zf.infolist() if i.filename.endswith(".lua")]
    dates = [i.date_time for i in luas]
    util = zf.read("script/utility.lua")
    proc = zf.read("script/procedure.lua")
    xc = aux_crosscheck(zip_path, agg, conn)
    setname_n = sum(1 for line in open(strings_path, encoding="utf-8", errors="replace")
                    if line.startswith("!setname")) if strings_path else -1
    m = {
        "脚本包": {"路径": zip_path, "SHA-256": sha256_file(zip_path),
                   "条目数": len(zf.namelist()),
                   "lua数（含公共库2件）": len(luas),
                   "卡片脚本数（c*.lua，清点对象）": len(luas) - 2,
                   "内容日期范围": f"{min(dates)} ~ {max(dates)}"},
        "公共库": {
            "来源确认": "zip 同包随附（script/utility.lua + script/procedure.lua）",
            "utility.lua SHA-256": hashlib.sha256(util).hexdigest(),
            "procedure.lua SHA-256": hashlib.sha256(proc).hexdigest(),
            "辅助签名核对": f"库函数 {xc['lib_funcs']} + 库字段 {xc['lib_fields']} + "
                            f"脚本内 aux 扩展 {xc['script_defined']} 覆盖全池引用 "
                            f"{xc['used']} 个；库外引用 {len(xc['missing'])} 个"
                            + (f" {xc['missing'][:8]}" if xc["missing"] else "（无）"),
            "库外引用涉及脚本数": f"{len(xc['unconfirmed'])}（详见①-3）"},
        "常量表": "zip 内无 constant.lua；常量由引擎注入（YGOSharp 核心），⑤引擎对照核实",
        "卡片数据库": {"路径": cdb_path, "SHA-256": sha256_file(cdb_path),
                       "datas 行数": _cdb_count(cdb_path)},
        "卡名字符串": {"路径": strings_path, "SHA-256": sha256_file(strings_path),
                       "!setname 行数": setname_n},
        "引擎": {"MDPro3.exe ProductVersion": _exe_version(_ENGINE_EXE),
                  "ocgcore.dll": "存在；无版本资源（ProductName 均空）",
                  "参考源码仓库": "github.com/SethPDA/MDPro3（仅对照用）"},
        "解析器": {"luaparser": _parser_version(),
                    "Python": _py_version(),
                    "维护者声明": "解析成功不等价同版 luac 校验（记录在案）"},
        "转换规则": "尚未建立（③阶段生成，届时带版本号）",
        "辅助核对耗时秒": xc["seconds"],
    }
    _write_md(m, xc, out_path, zip_path, cdb_path, strings_path)
    return m, xc["unconfirmed"]


_ENGINE_EXE = "D:/software/MDPro3/MDPro3.exe"


def _iter_files(conn):
    import json
    for row in conn.execute("SELECT path,sha256,encoding,parse_ok,error,stats_json FROM file"):
        yield row[0], row[1], row[2], row[3], row[4], (json.loads(row[5]) if row[5] else None)


def _parser_version():
    try:
        from importlib.metadata import version
        return version("luaparser")
    except Exception:
        return "未知"


def _py_version():
    import sys
    return sys.version.split()[0]


def _write_md(m, xc, out_path, zip_path, cdb_path, strings_path):
    cmd = (f"python -m script_model.cli manifest --zip {zip_path} "
           f"--cdb {cdb_path} --strings {strings_path}")
    lines = ["# ①-1 版本清单", "", f"> 生成命令：`{cmd}`", "",
             "> 规则：依赖版本来源确认后使用，记录出处与文件哈希；函数签名核对仅作辅助。",
             ""]
    for k, v in m.items():
        if isinstance(v, dict):
            lines.append(f"## {k}")
            lines.extend(f"- {ik}：{iv}" for ik, iv in v.items())
        else:
            lines.append(f"- **{k}**：{v}")
        lines.append("")
    if xc["missing"]:
        lines += ["## 库外 aux 引用（辅助核对差集，进①-3）", ""]
        for p, ns in xc["unconfirmed"][:20]:
            lines.append(f"- `{p}`：{ns}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
