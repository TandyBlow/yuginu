# -*- coding: utf-8 -*-
"""manifest — ①-1 版本清单：出处 + 文件哈希 + 依赖来源确认 + 构建一致性核对。

规则（评审定稿）：
- 依赖版本来源确认后使用，记录出处与文件哈希；签名核对仅作辅助。
- aux 依赖判定按"函数/字段/使用方式/加载关系"由 auxcheck.py 承担——=nil 不算
  函数定义；跨脚本定义记未解析并列定义文件。
- **构建一致性**：manifest/report 前核对数据库 build_zip_hash 与当前 --zip 哈希，
  不一致即拒绝出报告（防止报告与库错配）。
"""
import hashlib
import os
import sqlite3
import subprocess
import re
import zipfile

_CARD = re.compile(r"script/c\d+\.lua")

from . import auxcheck
from .run import load_all

_ENGINE_DIR = "D:/software/MDPro3"


class BuildMismatch(RuntimeError):
    pass


def _scrub(s):
    """产物中的路径脱敏：家目录以 ~ 呈现，不携带部署机用户名/绝对路径。"""
    home = os.path.expanduser("~")
    return s.replace(home, "~") if home and home != "/" else s


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_build_matches(conn, zip_path):
    """报告命令的放行条件（评审 v3）：哈希存在且一致、构建已完成、文件集一致。"""
    actual = sha256_file(zip_path)
    recorded = None
    row = conn.execute(
        "SELECT value FROM meta WHERE key='build_zip_hash'").fetchone()
    if row:
        recorded = row[0]
    if not recorded:
        raise BuildMismatch("数据库没有 build_zip_hash（空库或未跑过 inventory），拒绝出报告")
    done = conn.execute(
        "SELECT value FROM meta WHERE key='build_complete'").fetchone()
    if not done or done[0] != "1":
        raise BuildMismatch("构建未完成（build_complete≠1），拒绝出报告")
    if recorded != actual:
        raise BuildMismatch(
            f"数据库所属构建 zip_hash={recorded[:16]}… 与当前 zip {actual[:16]}… 不一致，"
            f"请先重跑 inventory（python -m script_model.cli inventory）")
    zf = zipfile.ZipFile(zip_path)
    expect = set()
    for name in zf.namelist():
        if name.endswith(".lua") and _CARD.fullmatch(name):
            expect.add((name, "card"))   # 正则：constant.lua 同以 c 开头
        elif name in ("script/constant.lua", "script/utility.lua",
                      "script/procedure.lua"):
            expect.add((name, "lib"))
    got = {(p, k) for p, k in conn.execute("SELECT path,kind FROM file")}
    if got != expect:
        missing, extra = expect - got, got - expect
        raise BuildMismatch(
            f"文件集不符：缺 {len(missing)} 项（如 {sorted(missing)[:2]}）、"
            f"多 {len(extra)} 项（如 {sorted(extra)[:2]}），拒绝出报告")
    return actual


def _exe_version(path):
    if os.name != "nt":
        return "非 Windows 环境不查（版本串见本机清单）"
    try:
        r = subprocess.run(
            ["powershell", "-Command",
             f"(Get-Item '{path}').VersionInfo.ProductVersion"],
            capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or "无版本资源"
    except Exception:
        return "查询失败"


def _engine_facts(engine_dir):
    exe = os.path.join(engine_dir, "MDPro3.exe")
    core = os.path.join(engine_dir, "MDPro3_Data/Plugins/x86_64/ocgcore.dll")
    out = {}
    for key, path in (("MDPro3.exe", exe), ("ocgcore.dll", core)):
        if not os.path.exists(path):
            out[key] = "文件不存在"
            continue
        out[f"{key} SHA-256"] = sha256_file(path)
        out[f"{key} 大小"] = os.path.getsize(path)
        out[f"{key} ProductVersion"] = _exe_version(path)
    return out


def _cdb_count(path):
    try:
        conn = sqlite3.connect(path)
        n = conn.execute("SELECT COUNT(*) FROM datas").fetchone()[0]
        conn.close()
        return n
    except Exception:
        return -1


def _parser_version():
    try:
        from importlib.metadata import version
        return version("luaparser")
    except Exception:
        return "未知"


def build_manifest(zip_path, cdb_path, strings_path, agg, conn, out_path,
                   engine_dir=None):
    actual_hash = ensure_build_matches(conn, zip_path)
    zf = zipfile.ZipFile(zip_path)
    luas = [i for i in zf.infolist() if i.filename.endswith(".lua")]
    dates = [i.date_time for i in luas]
    const, util, proc = (zf.read("script/constant.lua"),
                         zf.read("script/utility.lua"),
                         zf.read("script/procedure.lua"))
    rows = list(load_all(conn))
    xc = auxcheck.check(rows)
    setname_n = sum(1 for line in open(strings_path, encoding="utf-8", errors="replace")
                    if line.startswith("!setname")) if strings_path else -1
    m = {
        "构建一致性": {"数据库 build_zip_hash": actual_hash,
                        "核对结果": "一致（manifest/report 前强制核对）"},
        "脚本包": {"路径": _scrub(zip_path), "SHA-256": actual_hash,
                   "条目数": len(zf.namelist()),
                   "lua数（含公共库3件）": len(luas),
                   "卡片脚本数（c<数字>.lua）": sum(1 for i in luas if _CARD.fullmatch(i.filename)),
                   "内容日期范围": f"{min(dates)} ~ {max(dates)}"},
        "公共库": {"来源确认": "zip 同包随附（script/constant.lua + "
                              "script/utility.lua + script/procedure.lua）",
                   "constant.lua SHA-256": hashlib.sha256(const).hexdigest(),
                   "utility.lua SHA-256": hashlib.sha256(util).hexdigest(),
                   "procedure.lua SHA-256": hashlib.sha256(proc).hexdigest(),
                   "AST 清点": "三件均入池（kind=lib），控制流/函数/依赖进结构统计"},
        "aux 依赖判定": {
            "库可调用名": xc["lib_funcs"], "库字段名": xc["lib_fields"],
            "卡片脚本内自定义 aux 的文件数": xc["card_def_files"],
            "全池调用": xc["calls"], "全池引用": xc["refs"],
            "已覆盖": xc["covered"], "未解析": len(xc["unresolved"]),
            "口径": "调用要求可调用定义；引用要求有声明；=nil 不算函数定义；"
                    "跨脚本定义记未解析（加载顺序静态不可知）"},
        "常量表": "script/constant.lua 定义常量（SHA 见公共库）；引擎注入值待⑤对照",
        "卡片数据库": {"路径": _scrub(cdb_path), "SHA-256": sha256_file(cdb_path),
                       "datas 行数": _cdb_count(cdb_path)},
        "卡名字符串": {"路径": _scrub(strings_path), "SHA-256": sha256_file(strings_path),
                       "!setname 行数": setname_n},
        "引擎": _engine_facts(engine_dir or _ENGINE_DIR)
                | {"参考源码仓库": "github.com/SethPDA/MDPro3（仅对照用）"},
        "解析器": {"luaparser": _parser_version(),
                    "维护者声明": "解析成功不等价同版 luac 校验（记录在案）"},
        "转换规则": "尚未建立（③阶段生成，届时带版本号）",
    }
    _write_md(m, xc, out_path, zip_path, cdb_path, strings_path)
    return m, xc


def _write_md(m, xc, out_path, zip_path, cdb_path, strings_path):
    cmd = (f"python -m script_model.cli manifest --zip {_scrub(zip_path)} "
           f"--cdb {_scrub(cdb_path)} --strings {_scrub(strings_path)}")
    lines = ["# ①-1 版本清单", "", f"> 生成命令：`{cmd}`", "",
             "> 规则：依赖版本来源确认后使用，记录出处与文件哈希；签名核对仅作辅助。", ""]
    for k, v in m.items():
        if isinstance(v, dict):
            lines.append(f"## {k}")
            lines.extend(f"- {ik}：{iv}" for ik, iv in v.items())
        else:
            lines.append(f"- **{k}**：{v}")
        lines.append("")
    if xc["unresolved"]:
        lines += [f"## aux 未解析明细（{len(xc['unresolved'])} 条，进①-3）", ""]
        for p, name, use, where in xc["unresolved"][:40]:
            lines.append(f"- `{p}`：{use} `aux.{name}` → {where}")
        if len(xc["unresolved"]) > 40:
            lines.append(f"- …其余 {len(xc['unresolved']) - 40} 条见①-3 明细")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
