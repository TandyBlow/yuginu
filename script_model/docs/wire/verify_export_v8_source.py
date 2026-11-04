# -*- coding: utf-8 -*-
"""独立 v8 核验（源证据重放面+独立折叠）：零生产导入，仅复用已关闭独立
镜像（verify_actions_mirror/verify_reasons_mirror）。对 v8 atoms 全行过
镜像身份闸并重放声明参数/词项/运算/opaque 首阻断（指针逐个回查且属本行
site 子树，SEARCH/SEND_TO_HAND 双记录事实相等，不以「与旁路相同」替代
源侧重放）；retally=从 replay 节点类型独立折叠两层摘要（计数映射排序键、
族/维层 sorted 展开），供摘要面对账 coverage.parameters_summary。
"""
import argparse
import collections
import json
import pathlib
import sqlite3
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from verify_actions_mirror import DIMS, dimension, identity
from verify_reasons_mirror import facts, resolve

NO_DIM_SHAPE = {"applicable": False, "dimensions": {}}
NO_REASON_SHAPE = {"applicable": False, "reason": None, "syntax": None}
STATES = ("const", "non_literal", "missing")
FORMS = ("const", "composition", "opaque", "missing")
_C = collections.Counter
_slot = lambda: {"rows": 0, "states": _C({s: 0 for s in STATES}),  # noqa: E731
                 "const_names": _C(), "non_const_nodes": _C()}
_bucket = lambda: {"rows": 0, "root_states": _C({s: 0 for s in STATES}),  # noqa: E731
                   "syntax_forms": _C({f: 0 for f in FORMS}),
                   "root_nodes": _C(), "root_const_names": _C(),
                   "term_occurrences": _C(),
                   "operator_occurrences": _C({"+": 0, "|": 0}),
                   "opaque_why": _C()}


def _sorted_counters(mapping):
    return {k: dict(sorted(v.items())) if isinstance(
        v, collections.Counter) else v for k, v in mapping.items()}


def retally(atoms, kinds):
    """独立折叠两层摘要（镜像固定口径，零生产导入）：节点类型来自 replay
    的 kinds；计数映射按排序键写出、族/维层 sorted 展开，返回摘要同构。"""
    pool = {"rows": 0, "a_app": 0, "r_app": 0, "inst": 0,
            "a_fam": collections.Counter(), "r_fam": collections.Counter(),
            "dims": {}, "reasons": {}, "rptr": set(), "tptr": set()}
    for atom in atoms:
        pool["rows"] += 1
        act, rea = atom["actions"], atom["reasons"]
        pool["a_fam"][atom["atom_type"]] += 1
        pool["r_fam"][atom["atom_type"]] += 1
        info = kinds[(atom["path"], atom["site"], atom["atom_type"])]
        if act["applicable"]:
            pool["a_app"] += 1
            for name, st in act["dimensions"].items():
                slot = pool["dims"].setdefault(atom["atom_type"], {}) \
                    .setdefault(name, _slot())
                slot["rows"] += 1
                slot["states"][st["lit"]] += 1
                pool["inst"] += 1
                if st["lit"] == "const":
                    slot["const_names"][st["value"]] += 1
                elif st["lit"] == "non_literal":
                    slot["non_const_nodes"][info["dims"][name]] += 1
        if rea["applicable"]:
            pool["r_app"] += 1
            bucket = pool["reasons"].setdefault(atom["atom_type"], _bucket())
            reason, syntax = rea["reason"], rea["syntax"]
            bucket["rows"] += 1
            bucket["root_states"][reason["lit"]] += 1
            bucket["syntax_forms"][syntax["form"]] += 1
            if reason["ptr"] is not None:
                pool["rptr"].add((atom["path"], reason["ptr"]))
                bucket["root_nodes"][info["root"]] += 1
            if reason["lit"] == "const":
                bucket["root_const_names"][reason["value"]] += 1
            for term in syntax["terms"]:
                bucket["term_occurrences"][term["name"]] += 1
                pool["tptr"].add((atom["path"], term["ptr"]))
            bucket["operator_occurrences"].update(
                o["op"] for o in syntax["operators"])
            if syntax["why"] is not None:
                bucket["opaque_why"][syntax["why"]] += 1
    base = {"records": pool["rows"], "unique_path_site_atom": pool["rows"]}
    return {"schema_version": 1, "rows": pool["rows"],
            "actions": {"key_check": {**base, "applicable": pool["a_app"],
                                      "not_applicable": pool["rows"]
                                      - pool["a_app"]},
                        "by_family": dict(sorted(pool["a_fam"].items())),
                        "dimension_instances": pool["inst"],
                        "dimensions": {fam: {name: _sorted_counters(slot)
                                             for name, slot in
                                             sorted(dd.items())}
                                       for fam, dd in
                                       sorted(pool["dims"].items())}},
            "reasons": {"key_check": {**base, "applicable": pool["r_app"],
                                      "not_applicable": pool["rows"]
                                      - pool["r_app"]},
                        "by_family": dict(sorted(pool["r_fam"].items())),
                        "reasons": {fam: _sorted_counters(bucket)
                                    for fam, bucket in
                                    sorted(pool["reasons"].items())},
                        "unique_reason_pointers": len(pool["rptr"]),
                        "unique_term_pointers": len(pool["tptr"])}}


def _blobs(db):
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return dict(conn.execute("SELECT path,json FROM v2_script"))
    finally:
        conn.close()


def replay(atoms, db):
    """全行源侧重放；返回 (节点类型表, 重放指针数)。"""
    index = {(r["path"], r["site"], r["atom_type"]): r for r in atoms}
    assert len(index) == len(atoms), "duplicate v8 identity"
    blobs = _blobs(db)
    cache, kinds, pointers = {}, {}, 0
    for key, row in index.items():
        path, site, atom = key
        assert path in blobs, f"source missing {path}"
        if path not in cache:
            cache[path] = json.loads(blobs[path])
        script = cache[path]
        identity(script, site, row["function"], atom)
        kind = {"dims": {}, "root": None}
        if atom in DIMS:
            states, dim_kinds = dimension(script, site, atom)
            assert row["actions"] == {"applicable": True,
                                      "dimensions": states}, \
                f"actions replay {key}"
            kind["dims"] = dim_kinds
        else:
            assert row["actions"] == NO_DIM_SHAPE, f"actions shape {key}"
        reason, syntax, root = facts(script, row)
        if reason is None:
            assert row["reasons"] == NO_REASON_SHAPE, f"reasons shape {key}"
        else:
            assert row["reasons"] == {"applicable": True,
                                      "reason": reason,
                                      "syntax": syntax}, \
                f"reasons replay {key}"
            kind["root"] = root
            pointers += _subtree(script, reason, syntax)
            if atom == "SEARCH":
                peer = index.get((path, site, "SEND_TO_HAND"))
                assert peer is not None, "SEARCH base record absent"
                assert peer["reasons"]["reason"] == reason \
                    and peer["reasons"]["syntax"] == syntax, "peer facts"
        kinds[key] = kind
    return kinds, pointers


def _subtree(script, reason, syntax):
    """词项/运算/ opaque 首阻断逐指针回查并验证子树归属；返回次数。"""
    pointers = 0
    if reason["ptr"] is not None:
        resolve(script, reason["ptr"])
        pointers += 1
    for word in syntax["terms"]:
        node = resolve(script, word["ptr"])
        assert node["node"] == "ConstRef" \
            and node["name"] == word["name"], "term node"
        assert word["ptr"] == reason["ptr"] or word["ptr"].startswith(
            reason["ptr"] + "/"), "term subtree"
        pointers += 1
    for op in syntax["operators"]:
        node = resolve(script, op["ptr"])
        assert node["node"] == "BinOp" and node["op"] == op["op"], "op node"
        assert op["ptr"] == reason["ptr"] or op["ptr"].startswith(
            reason["ptr"] + "/"), "operator subtree"
        pointers += 1
    if syntax["opaque_at"] is not None:
        assert syntax["form"] == "opaque" and not syntax["terms"] \
            and not syntax["operators"], "opaque shape"
        resolve(script, syntax["opaque_at"])
        pointers += 1
    return pointers


if __name__ == "__main__":
    here = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=pathlib.Path, default=here / "export_v8")
    parser.add_argument("--db", default="script_model/_out/v2.sqlite3")
    parser.add_argument("--report", type=pathlib.Path,
                        default=here / "export-v8-source-verification.json")
    args = parser.parse_args()
    rows = [json.loads(line) for line in
            (args.art / "atoms.jsonl").read_text(encoding="utf-8")
            .splitlines()]
    _kinds, pointers = replay(rows, args.db)
    pathlib.Path(args.report).write_text(
        json.dumps({"rows": len(rows), "replayed_pointers": pointers},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(rows), "replayed_pointers": pointers}))
