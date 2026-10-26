# -*- coding: utf-8 -*-
"""verify_export_v8_anchors — v8 核验内嵌锚（新增做法，计划 §六.5）。

产物不入库后，这是新鲜克隆里唯一仓库侧对照锚。内嵌：38 件冻结清单
（v6/v7 双跑四件+guards、S1/S2/S3/actions/reasons 双跑行与 coverage，
与 review_outputs/v8-plan-review/frozen-sha256.json 同值）、三源 SHA 与
atoms 投影 SHA（probe.json 记录值）。--frozen-manifest 允许本地清单
（{相对路径: sha256}）覆盖内嵌 38 件；三源与投影 SHA 恒为定数不覆盖。
核验在持有冻结件的机器上运行本清单做漂移闸；零生产导入。
"""
import hashlib
import json
import pathlib

PROJECTION_SHA256 = \
    "00d208842d076ffe106a05f378aa65b54d31bdf95a6ff8178ef6b5d103d1bed6"
SOURCE_SHA256 = {
    "v7_atoms":
        "578d15206def6c65c9aad09b33f7d88f512d68c75a4c84229280d568ba8d4b56",
    "actions":
        "9749884d299d2b5a0970ad5da68d9b1ebbdf231910c92c520ba3154a160231ce",
    "reasons":
        "4eab1931302630a2334daabf526d97463859c619e7a296011356fe205697d2a5"}

MANIFEST = {
    "script_model/docs/wire/export_v6/atoms.jsonl":
        "68c5080fe1b1a00d3a5453f9dfb22e6266420f18be7853042012ab4fc8655c54",
    "script_model/docs/wire/export_v6/coverage.json":
        "f137bd11471f1f427c1269cf3bd38811ec3a8b990fc1146e8f6871d76fa6a4bf",
    "script_model/docs/wire/export_v6/gaps.jsonl":
        "b06b839f28d5aaaf26127cbb1f21519c9d0e9da34af38e044dac6c76ec68abf5",
    "script_model/docs/wire/export_v6/run.json":
        "3d3560cc8d2b0b2161628a8904c08f976f389724ed9c2fec6f92b62d0239e553",
    "script_model/docs/wire/export_v6_repeat/atoms.jsonl":
        "68c5080fe1b1a00d3a5453f9dfb22e6266420f18be7853042012ab4fc8655c54",
    "script_model/docs/wire/export_v6_repeat/coverage.json":
        "f137bd11471f1f427c1269cf3bd38811ec3a8b990fc1146e8f6871d76fa6a4bf",
    "script_model/docs/wire/export_v6_repeat/gaps.jsonl":
        "b06b839f28d5aaaf26127cbb1f21519c9d0e9da34af38e044dac6c76ec68abf5",
    "script_model/docs/wire/export_v6_repeat/run.json":
        "405051a6731559ac75f05a227ff12a6c171db5c2ec57742d04651d401186ce4e",
    "script_model/docs/wire/export_v7/atoms.jsonl":
        "578d15206def6c65c9aad09b33f7d88f512d68c75a4c84229280d568ba8d4b56",
    "script_model/docs/wire/export_v7/coverage.json":
        "d6fbcbee45fa87a64d733941ee6232507e3771ff48da082590e02aa24f024145",
    "script_model/docs/wire/export_v7/gaps.jsonl":
        "b06b839f28d5aaaf26127cbb1f21519c9d0e9da34af38e044dac6c76ec68abf5",
    "script_model/docs/wire/export_v7/guards.jsonl":
        "f91745c67aec752d8cd9ffc068b57e8815fa4e15cf227dff3c4fe7a9c8a9c2dc",
    "script_model/docs/wire/export_v7/run.json":
        "901e5d3845c90badbe28d5579a493537a9500b7754d3756ccb0b7a4c274d104e",
    "script_model/docs/wire/export_v7_repeat/atoms.jsonl":
        "578d15206def6c65c9aad09b33f7d88f512d68c75a4c84229280d568ba8d4b56",
    "script_model/docs/wire/export_v7_repeat/coverage.json":
        "d6fbcbee45fa87a64d733941ee6232507e3771ff48da082590e02aa24f024145",
    "script_model/docs/wire/export_v7_repeat/gaps.jsonl":
        "b06b839f28d5aaaf26127cbb1f21519c9d0e9da34af38e044dac6c76ec68abf5",
    "script_model/docs/wire/export_v7_repeat/guards.jsonl":
        "f91745c67aec752d8cd9ffc068b57e8815fa4e15cf227dff3c4fe7a9c8a9c2dc",
    "script_model/docs/wire/export_v7_repeat/run.json":
        "cae82c9e582ab209e92d780ba0eb5ec732256401a17e75ec7001570690b67dd6",
    "script_model/docs/wire/semantics-actions/semantics-actions-coverage.json":
        "f7af5e87d8877be8648e6abca2e24f4db1d212447d65335c7a87832ea8dda2e7",
    "script_model/docs/wire/semantics-actions/semantics-actions.jsonl":
        "9749884d299d2b5a0970ad5da68d9b1ebbdf231910c92c520ba3154a160231ce",
    "script_model/docs/wire/semantics-actions_repeat/semantics-actions-coverage.json":
        "f7af5e87d8877be8648e6abca2e24f4db1d212447d65335c7a87832ea8dda2e7",
    "script_model/docs/wire/semantics-actions_repeat/semantics-actions.jsonl":
        "9749884d299d2b5a0970ad5da68d9b1ebbdf231910c92c520ba3154a160231ce",
    "script_model/docs/wire/semantics-guards/semantics-guards-coverage.json":
        "f4778c249e31f1d68fc763ad4750d2824515ce80ce50897bacb76b641f20079b",
    "script_model/docs/wire/semantics-guards/semantics-guards.jsonl":
        "f91745c67aec752d8cd9ffc068b57e8815fa4e15cf227dff3c4fe7a9c8a9c2dc",
    "script_model/docs/wire/semantics-guards_repeat/semantics-guards-coverage.json":
        "f4778c249e31f1d68fc763ad4750d2824515ce80ce50897bacb76b641f20079b",
    "script_model/docs/wire/semantics-guards_repeat/semantics-guards.jsonl":
        "f91745c67aec752d8cd9ffc068b57e8815fa4e15cf227dff3c4fe7a9c8a9c2dc",
    "script_model/docs/wire/semantics-reasons/semantics-reasons-coverage.json":
        "08a9841b0565234b6ea389ad60090a5d8b71825c5b32f6ecc77aeb877fb82b5c",
    "script_model/docs/wire/semantics-reasons/semantics-reasons.jsonl":
        "4eab1931302630a2334daabf526d97463859c619e7a296011356fe205697d2a5",
    "script_model/docs/wire/semantics-reasons_repeat/semantics-reasons-coverage.json":
        "08a9841b0565234b6ea389ad60090a5d8b71825c5b32f6ecc77aeb877fb82b5c",
    "script_model/docs/wire/semantics-reasons_repeat/semantics-reasons.jsonl":
        "4eab1931302630a2334daabf526d97463859c619e7a296011356fe205697d2a5",
    "script_model/docs/wire/semantics-targets/semantics-targets-coverage.json":
        "74ee40559e11492249a01ba7960fc71625b336d0a76344ce095abf30907f601b",
    "script_model/docs/wire/semantics-targets/semantics-targets.jsonl":
        "b87d9ce43802cf9cf6709d92bef337b9f4b357298c40636499d0b676d1895165",
    "script_model/docs/wire/semantics-targets_repeat/semantics-targets-coverage.json":
        "74ee40559e11492249a01ba7960fc71625b336d0a76344ce095abf30907f601b",
    "script_model/docs/wire/semantics-targets_repeat/semantics-targets.jsonl":
        "b87d9ce43802cf9cf6709d92bef337b9f4b357298c40636499d0b676d1895165",
    "script_model/docs/wire/semantics_v2/semantics-coverage.json":
        "d47a1a4239104d735fedf54a8be210ff1c70ee409f87147943c6a326b87a4a94",
    "script_model/docs/wire/semantics_v2/semantics.jsonl":
        "8af67c903ee480cb93f64b11cf141d7ebec9e5e20496356e7f6f6ba69851105e",
    "script_model/docs/wire/semantics_v2_repeat/semantics-coverage.json":
        "d47a1a4239104d735fedf54a8be210ff1c70ee409f87147943c6a326b87a4a94",
    "script_model/docs/wire/semantics_v2_repeat/semantics.jsonl":
        "8af67c903ee480cb93f64b11cf141d7ebec9e5e20496356e7f6f6ba69851105e"}


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def load_manifest(override):
    """内嵌 38 件清单，或 --frozen-manifest 本地清单 JSON 覆盖。"""
    if not override:
        return dict(MANIFEST)
    data = json.loads(pathlib.Path(override).read_text(encoding="utf-8"))
    assert isinstance(data, dict) and data, "frozen manifest shape"
    return data


def check_manifest(manifest, root):
    """漂移闸：清单内每件存在且哈希相等；返回核验件数。"""
    root = pathlib.Path(root)
    for rel in sorted(manifest):
        path = root / rel
        assert path.is_file(), f"frozen file missing {rel}"
        assert sha(path) == manifest[rel], f"frozen drift {rel}"
    return len(manifest)
