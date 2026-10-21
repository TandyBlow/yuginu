"""每次原生场景单独进程；崩溃/超时由父进程作为失败收集。"""
import json
import sys

from .corpus import Corpus
from .extended import cases_extra
from .run import run
from .scenarios import cases


def main():
    name, mode = sys.argv[1:3]
    case = next(c for c in cases() + cases_extra() if c["name"] == name)
    corpus = Corpus()
    try:
        print(json.dumps(run(corpus, case, mode), ensure_ascii=True))
    finally:
        corpus.close()


if __name__ == "__main__":
    main()
