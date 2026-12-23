"""Shared I/O, timing, statistics and resource helpers for R15."""
import csv
import json
import math
import time
from pathlib import Path

R15_DIR = Path(__file__).resolve().parent
OUT_DIR = R15_DIR.parent / "r15_results"
CACHE_DIR = R15_DIR.parent / "r15_cache"
R14_RESULTS = R15_DIR.parent / "r14_results"


def ensure_dir(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return p


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_csv(path, rows, fieldnames=None):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return p


def rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 1048576.0, 1)
    except Exception:
        return None


def peak_rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().peak_wset / 1048576.0, 1)
    except Exception:
        return rss_mb()


class Timer:
    def __init__(self):
        self.t0 = time.perf_counter()
        self.rss0 = rss_mb()
        self.peak = peak_rss_mb()

    def stats(self, **extra):
        out = {
            "elapsed_sec": round(time.perf_counter() - self.t0, 4),
            "rss_start_mb": self.rss0,
            "rss_end_mb": rss_mb(),
            "peak_rss_mb": peak_rss_mb(),
        }
        out.update(extra)
        return out


def wilson_ci(k, n, z=1.96):
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, centre - half), 6),
            round(min(1.0, centre + half), 6)]


def hoeffding_anytime_ci(k, n, alpha=0.05):
    """Anytime-valid (union-bound over k<=n) CI for a Bernoulli mean."""
    if n <= 0:
        return [0.0, 1.0]
    eps = math.sqrt(math.log(2.0 * n * n / alpha) / (2.0 * n))
    p = k / n
    return [round(max(0.0, p - eps), 6), round(min(1.0, p + eps), 6)]


def num(x):
    if x is None:
        return None
    if isinstance(x, float):
        return round(x, 8)
    try:
        return round(float(x), 8)
    except Exception:
        return x


def write_svg_lines(path, title, series, xlabel="x", ylabel="y",
                    width=760, height=420):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    left, right, top, bottom = 64, 24, 48, 48
    W, H = width, height
    xs = [x for pts in series.values() for x, _ in pts]
    ys = [y for pts in series.values() for _, y in pts]
    x0, x1 = (min(xs), max(xs)) if xs else (0, 1)
    y0, y1 = (min(ys), max(ys)) if ys else (0, 1)
    if x0 == x1:
        x1 = x0 + 1
    if y0 == y1:
        y1 = y0 + 1
    pad = (y1 - y0) * 0.08
    y0, y1 = y0 - pad, y1 + pad

    def sx(x):
        return left + (x - x0) / (x1 - x0) * (W - left - right)

    def sy(y):
        return H - bottom - (y - y0) / (y1 - y0) * (H - top - bottom)

    colors = ["#2563eb", "#dc2626", "#16a34a", "#9333ea",
              "#ea580c", "#0891b2", "#4d7c0f", "#be123c"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{W/2}" y="24" text-anchor="middle" font-family="sans-serif" '
        f'font-size="16" fill="#111">{title}</text>',
    ]
    for i in range(5):
        yv = y0 + (y1 - y0) * i / 4
        yy = sy(yv)
        parts.append(f'<line x1="{left}" y1="{yy:.1f}" x2="{W-right}" '
                     f'y2="{yy:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        parts.append(f'<text x="{left-6}" y="{yy+4:.1f}" text-anchor="end" '
                     f'font-family="sans-serif" font-size="11" fill="#555">'
                     f'{yv:.3g}</text>')
    parts.append(f'<line x1="{left}" y1="{H-bottom}" x2="{W-right}" '
                 f'y2="{H-bottom}" stroke="#374151" stroke-width="1"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" '
                 f'y2="{H-bottom}" stroke="#374151" stroke-width="1"/>')
    for i in range(5):
        xv = x0 + (x1 - x0) * i / 4
        xx = sx(xv)
        parts.append(f'<line x1="{xx:.1f}" y1="{H-bottom}" x2="{xx:.1f}" '
                     f'y2="{H-bottom+4}" stroke="#374151"/>')
        parts.append(f'<text x="{xx:.1f}" y="{H-bottom+18}" '
                     f'text-anchor="middle" font-family="sans-serif" '
                     f'font-size="11" fill="#555">{xv:.3g}</text>')
    parts.append(f'<text x="{W/2}" y="{H-10}" text-anchor="middle" '
                 f'font-family="sans-serif" font-size="12" fill="#333">{xlabel}</text>')
    parts.append(f'<text x="16" y="{H/2}" text-anchor="middle" '
                 f'transform="rotate(-90 16 {H/2})" font-family="sans-serif" '
                 f'font-size="12" fill="#333">{ylabel}</text>')
    for i, (name, pts) in enumerate(series.items()):
        if not pts:
            continue
        color = colors[i % len(colors)]
        d = " ".join(("M" if j == 0 else "L") + f"{sx(x):.1f},{sy(y):.1f}"
                     for j, (x, y) in enumerate(pts))
        parts.append(f'<path d="{d}" fill="none" stroke="{color}" '
                     f'stroke-width="2"/>')
        for x, y in pts:
            parts.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="3" '
                         f'fill="{color}"/>')
        lx = W - right - 148
        ly = top + 16 + i * 18
        parts.append(f'<line x1="{lx}" y1="{ly}" x2="{lx+22}" y2="{ly}" '
                     f'stroke="{color}" stroke-width="2"/>')
        parts.append(f'<text x="{lx+28}" y="{ly+4}" font-family="sans-serif" '
                     f'font-size="11" fill="#111">{name}</text>')
    parts.append("</svg>")
    p.write_text("\n".join(parts), encoding="utf-8")
    return p
