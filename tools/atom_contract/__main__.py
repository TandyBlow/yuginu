"""Incremental CLI. Every stage reads its own frozen inputs, never live parser code."""
import argparse
import os
import pathlib
from .common import write_json
from .snapshot import check_frozen, freeze


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['freeze', 'text', 'refs', 'report', 'lua', 'history', 'verify'])
    p.add_argument('--out', type=pathlib.Path, required=True)
    p.add_argument('--zip', type=pathlib.Path, default=pathlib.Path(
        os.environ.get('SCRIPT_MODEL_LUA_ZIP')
        or 'D:/software/MDPro3/Data/script.zip'))
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--limit', type=int)
    args = p.parse_args()
    out = args.out.resolve()
    root = pathlib.Path(__file__).resolve().parents[2]
    if args.stage == 'freeze':
        result = freeze(root, out, args.zip.resolve())
        from .alignment import align
        result['alignment'] = align(out)
        write_json(out / 'manifest.json', result)
        print(result['alignment'], flush=True)
        return
    check_frozen(out)
    if args.stage == 'text':
        from .text import scan
        print(scan(out, args.workers, args.limit))
    elif args.stage == 'refs':
        from .code_refs import scan_refs
        print(scan_refs(out))
        from .consumer_chains import scan_chains
        print(scan_chains(out))
    elif args.stage == 'report':
        from .report import build_report
        print(build_report(root, out))
    elif args.stage == 'lua':
        from .lua_evidence import inventory
        print(inventory(out))
    elif args.stage == 'history':
        from .history import inventory
        print(inventory(root, out))
    else:
        from .verify import verify
        print(verify(root, out))


if __name__ == '__main__':
    main()
