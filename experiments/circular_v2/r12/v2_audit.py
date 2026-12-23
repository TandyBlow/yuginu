"""Audit Lua V2 semantic coverage over the full pool (16 questions data)."""
import json
import sqlite3
from collections import Counter

from . import common
from .v2_audit_core import audit

V2_DB = "D:/others/yuginu/script_model/_out/v2.sqlite3"


def main():
    res = audit()
    common.write_json(common.OUT / "v2_audit.json", res)
    print(json.dumps(res["v2"], ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in res["index_audit"].items()
                      if not isinstance(v, dict)}, ensure_ascii=False,
                     indent=1))


if __name__ == "__main__":
    main()
