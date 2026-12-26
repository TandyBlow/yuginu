"""Generate R25.11.1 deliverable reports."""
import argparse

from experiments.circular_v2.r25111 import paths as P
from experiments.circular_v2.r25111 import reports_main, reports_docs
from experiments.circular_v2.r25111 import reports_tail, reports_tail2


def run(args):
    P.utf8_stdio(); P.ensure()
    reports_main.main_part()
    reports_docs.write_docs()
    reports_tail.run()
    reports_tail2.run()


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    run(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
