"""CSV and focus-summary helpers for R10 exchange output."""
import csv


def metrics_delta(a, b):
    out = {}
    for k, v in a.items():
        if isinstance(v, (int, float)) and isinstance(b.get(k), (int, float)):
            out[k] = round(float(v) - float(b[k]), 8)
    return out


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def summarize_focus(marginal, metric_keys):
    by = {}
    for r in marginal:
        key = (r["base"], r["focus"], r["step"])
        by.setdefault(key, []).append(r)
    out = []
    for key, rows in sorted(by.items()):
        vals = {m: [x["delta"].get(m) for x in rows
                    if isinstance(x["delta"].get(m), (int, float))]
                for m in metric_keys}
        rec = {"base": key[0], "focus": key[1], "step": key[2],
               "n_released_partners": len(rows), "by_metric": {}}
        for m, vs in vals.items():
            if not vs:
                continue
            sv = sorted(vs)
            rec["by_metric"][m] = {
                "min": sv[0], "max": sv[-1],
                "mean": round(sum(vs) / len(vs), 8),
                "median": sv[len(sv) // 2],
                "positive": sum(1 for v in vs if v > 0),
                "negative": sum(1 for v in vs if v < 0),
                "zero": sum(1 for v in vs if v == 0)}
        rec["rows"] = rows
        out.append(rec)
    return out
