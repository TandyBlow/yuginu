"""python -m script_model.engine [--out DIR]：同版引擎对照与 live 适配。"""
import argparse
from pathlib import Path

from .verify import verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "docs/consume/engine"))
    args = parser.parse_args()
    result = verify(args.out)
    print(f"engine verify: {sum(c['passed'] for c in result['comparisons'])}/{len(result['comparisons'])} scenarios; "
          f"{result['runtime']['resolved_total']} live requests; passed={result['passed']}")
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
