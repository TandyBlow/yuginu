"""Independent source traversal and frozen taxonomy loading; no producer import."""
import hashlib
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
CONTRACT = HERE / "completeness_contract"
ROOT = HERE.parents[2]
KINDS = frozenset(("Assign", "LocalAssign", "IfStep", "ReturnStep", "BinOp",
                   "FuncLit", "GotoStep", "LabelStep", "WhileStep", "RepeatStep",
                   "ForNumStep", "ForInStep", "DoStep"))


def sha(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def jsonl(path):
    with pathlib.Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def equal(left, right, label):
    assert json.dumps(left, sort_keys=True, ensure_ascii=False) == json.dumps(
        right, sort_keys=True, ensure_ascii=False), label


def ordered_equal(left, right, label):
    """Keep exact value/type checks and validate every contractual object order."""
    equal(left, right, label)
    pending = [(left, right, "")]
    while pending:
        actual, expected, pointer = pending.pop()
        if isinstance(expected, dict):
            assert list(actual) == list(expected), f"{label}: field order {pointer}"
            pending.extend((actual[k], expected[k], pointer + "/" + k) for k in expected)
        elif isinstance(expected, list):
            pending.extend((a, b, f"{pointer}/{i}") for i, (a, b) in enumerate(zip(actual, expected)))


def frozen_classifier():
    manifest = read(CONTRACT / "manifest.json")
    for name, digest in manifest.items():
        assert sha(CONTRACT / name) == digest, f"frozen contract {name}"
    # Only the reviewed, immutable specification implementation is loaded.
    sys.path.insert(0, str(CONTRACT))
    spec = importlib.util.spec_from_file_location("completeness_frozen_rules", CONTRACT / "rules_draft.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.classify, read(CONTRACT / "obligations.json")


def scan(document):
    nodes = {}
    stack = [("/functions", document.get("functions", {}), None),
             ("/top_body", document.get("top_body", {}), None)]
    while stack:
        ptr, value, parent_span = stack.pop()
        if isinstance(value, list):
            stack.extend((f"{ptr}/{i}", child, parent_span) for i, child in enumerate(value))
        elif isinstance(value, dict):
            kind = value.get("node")
            span = value.get("span", parent_span)
            if type(span) is not int:
                span = parent_span
            if kind in KINDS or kind in ("Call", "Invoke"):
                nodes[ptr] = (kind, span, value)
            for key, child in value.items():
                token = key.replace("~", "~0").replace("/", "~1")
                stack.append((ptr + "/" + token, child, span))
    for i, record in enumerate(document.get("effects", [])):
        nodes[f"/effects/{i}"] = ("EffectRecord", record.get("span"), record)
    nodes["/source"] = ("SourceRef", None, document.get("source", {}))
    return dict(sorted(nodes.items()))


def call_parts(node):
    if node["node"] == "Invoke":
        obj = node.get("obj", {})
        if obj.get("node") in ("Call", "Invoke"):
            return "chained_call", None, node.get("method")
        return ("field" if obj.get("node") in ("Name", "Field") else "other",
                obj.get("id") if obj.get("node") == "Name" else None, node.get("method"))
    callee = node.get("callee", {})
    kind = callee.get("node")
    if kind == "Field":
        obj = callee.get("obj", {})
        return "field", obj.get("id") if obj.get("node") == "Name" else None, callee.get("name")
    if kind == "Name":
        return "name", None, callee.get("id")
    if kind in ("Call", "Invoke"):
        return "chained_call", None, None
    return ("dynindex" if kind == "DynIndex" else "other"), None, None if kind == "DynIndex" else kind


def function(ptr):
    return ptr.split("/")[2].replace("~1", "/").replace("~0", "~") if ptr.startswith("/functions/") else None


def atom_refs():
    directory = HERE / "export_v8"
    for name, digest in read(CONTRACT / "v8.json").items():
        assert sha(directory / name) == digest, f"v8 drift {name}"
    refs = {}
    for atom in jsonl(directory / "atoms.jsonl"):
        refs.setdefault((atom["path"], atom["site"]), []).append(
            {"path": atom["path"], "site": atom["site"], "atom_type": atom["atom_type"],
             "function": atom["function"], "script_sha256": atom["script_sha256"],
             "relation": "action"})
    for group in refs.values():
        group.sort(key=lambda r: r["atom_type"])
    return refs
