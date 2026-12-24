"""Load R20 artifacts into a compact report context."""
import json

from . import paths


def load(name, default=None):
    p = paths.OUT / name
    if not p.exists():
        return default if default is not None else {}
    return json.loads(p.read_text(encoding="utf-8"))


def fmt_ci(c):
    if not c:
        return "n/a"
    return f"{100 * c[0]:.1f}%-{100 * c[1]:.1f}%"


def rate_line(d, label):
    if not d or d.get("n") in (None, 0):
        return f"- {label}: n=0"
    return (f"- {label}: {d.get('k')}/{d.get('n')} = "
            f"{100 * d['rate']:.2f}% (95% CI {fmt_ci(d.get('ci95'))})")


def build_context():
    c = {"repro": load("r19_repro_audit.json"),
         "dbdiff": load("db_fix_diff.json"),
         "audit": load("audit_predictions.json"),
         "cross": load("cross_build_audit.json"),
         "valfp": load("validation_fp_audit.json"),
         "disc": load("discovery.json"),
         "iter": load("optimization_rounds.json"),
         "v": load("v_contribution.json"),
         "val": load("validate_r20.json"),
         "inter": load("interference_r20.json"),
         "ev": load("evidence.json"),
         "diag": load("diagnosis.json"),
         "repair": load("repair_budget_study.json"),
         "metrics": load("metrics.json")}
    try:
        from . import probability
        c["toy"] = probability.toy_validation()
    except Exception:
        c["toy"] = {}
    return c
