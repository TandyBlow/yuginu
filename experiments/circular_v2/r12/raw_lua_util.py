"""Raw-Lua parser utility helpers."""
import re
import zipfile

SCRIPT_ZIP = "D:/software/MDPro3/Data/script.zip"
_TOK = re.compile(r"[A-Z][A-Z0-9_]+")


def _tokens(expr):
    return [t for t in _TOK.findall(expr or "")]


def _kind(tokens):
    s = set(tokens)
    if "EFFECT_TYPE_ACTIVATE" in s:
        return "activate"
    if "EFFECT_TYPE_IGNITION" in s:
        return "ignition"
    if "EFFECT_TYPE_QUICK_O" in s or "EFFECT_TYPE_QUICK_F" in s:
        return "quick"
    if "EFFECT_TYPE_TRIGGER_O" in s or "EFFECT_TYPE_TRIGGER_F" in s:
        return "trigger"
    if "EFFECT_TYPE_FIELD" in s:
        return "field"
    if "EFFECT_TYPE_CONTINUOUS" in s:
        return "continuous"
    return "unknown"


def all_scripts():
    with zipfile.ZipFile(SCRIPT_ZIP) as z:
        for n in z.namelist():
            m = re.search(r"script/c(\d+)\.lua$", n)
            if m:
                yield int(m.group(1)), z.read(n).decode("utf-8", "replace")
