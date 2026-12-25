"""Real-engine scenario registry for R25.4."""
from .engine_cases_ff import FF_CASES
from .engine_cases_vs import VS_CASES

CASES = FF_CASES + VS_CASES


def run_all():
    out = []
    for fn in CASES:
        try:
            out.append(fn())
        except Exception as exc:
            out.append({"id": fn.__name__, "ok": False,
                        "error": type(exc).__name__ + ":" + str(exc)})
    return out
