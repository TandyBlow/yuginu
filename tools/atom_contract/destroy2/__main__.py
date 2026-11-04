"""Explicit stage runner; never write within either approved input run."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['native', 'assembly', 'audit', 'implicit', 'verify'])
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--prior', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    for source in [args.base, args.prior]:
        if args.out.resolve() == source.resolve() or source.resolve() in args.out.resolve().parents:
            parser.error('Output cannot be inside an approved input run.')
    args.out.mkdir(parents=True, exist_ok=True)
    if args.stage == 'native':
        from .native import execute
        execute(args.base, args.out)
    elif args.stage == 'assembly':
        from .assembly import execute
        execute(args.base, args.prior, args.out)
    elif args.stage == 'audit':
        from .audit import audit
        audit(args.base, args.prior, args.out)
    elif args.stage == 'implicit':
        from .implicit import emit
        emit(args.base, args.prior, args.out)
    else:
        from .verify import verify
        verify(args.base, args.prior, args.out)


if __name__ == '__main__':
    main()
