"""Generate all R25.10.1 Markdown reports from saved JSON artifacts."""
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import report_core
from experiments.circular_v2.r25101 import report_general
from experiments.circular_v2.r25101 import report_routes


def build_all():
    P.ensure()
    files = []
    files += report_core.write()
    files += report_routes.write()
    files += report_general.write()
    return sorted(set(files))


def main(argv=None):
    P.utf8_stdio()
    files = build_all()
    print("reports:", files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
