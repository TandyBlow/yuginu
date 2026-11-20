"""Run a derived audit without modifying independently verified baseline artifacts."""
import argparse
import pathlib


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['prepare', 'trace', 'trace-extra', 'audit', 'implicit', 'verify'])
    p.add_argument('--base', type=pathlib.Path, required=True)
    p.add_argument('--out', type=pathlib.Path, required=True)
    p.add_argument('--workers', type=int, default=8)
    a = p.parse_args()
    base, out = a.base.resolve(), a.out.resolve()
    if base == out or base in out.parents:
        raise ValueError('Derived output must be outside the reviewed baseline directory')
    if a.stage == 'prepare':
        from .prepare import prepare
        print(prepare(base, out))
    elif a.stage in ['trace', 'trace-extra']:
        from .text_trace import trace
        print(trace(base, out, a.workers, extra=a.stage == 'trace-extra'))
    elif a.stage == 'implicit':
        from .implicit import contracts
        print(contracts(base, out))
    elif a.stage == 'audit':
        from .audit import audit
        print(audit(base, out))
    else:
        from .verify import verify
        print(verify(base, out))


if __name__ == '__main__':
    main()
