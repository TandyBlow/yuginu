"""Cross-archetype discovery CLI over a frozen candidate pool JSON."""
import argparse
import sys

from . import discover_pool as DP, paths as P


def _fmt(c):
    names = " / ".join(P.name(x) for x in c.get("cards") or [])
    return "%s | %s | %s | %s | target=%s" % (
        c.get("kind"), c.get("classification"), c.get("relation") or
        c.get("path"), names, c.get("target"))


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="R25.4 cross-archetype discovery")
    ap.add_argument("--pool", required=True)
    ap.add_argument("--size", type=int, default=50,
                    help="pool size key when --pool is a frozen pools bundle")
    ap.add_argument("--cross-archetype", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--verify-limit", type=int, default=2)
    ap.add_argument("--export")
    ap.add_argument("--show", type=int, default=40)
    args = ap.parse_args(argv)
    raw = P.read_json(args.pool)
    rec = raw
    if isinstance(raw, dict) and "pools" in raw:
        rec = raw["pools"][str(args.size)]
    print("候选池: %d 卡 sha=%s" % (len(rec["cids"]), rec.get("sha256_cids")))
    out = DP.discover_pool(rec, verify_limit=args.verify_limit or 2)
    print("耗时: %s | 图: %s" % (out["timing_sec"], out["graph_stats"]))
    print("候选数: %d | 分类: %s | 阈值: %s" % (
        out["n_candidates"], out["classification_counts"],
        out["candidate_classes"]))
    for c in out["candidates"][:args.show]:
        print("  " + _fmt(c))
    if out.get("candidates_truncated"):
        print("未显示候选: %d (保留在导出文件)" % out["candidates_truncated"])
    print("已引擎验证候选: %s" % out["engine_verified_candidates"])
    print("能力反向索引: %s" % {
        k: v["n_providers"] for k, v in out["path_b_capabilities"].items()})
    if args.export:
        from pathlib import Path
        out_path = Path(args.export).resolve()
        P.write_json(out_path, out)
        print("导出: %s" % out_path)


if __name__ == "__main__":
    main()
