"""Build the profile SVGs.

  hero-wide.svg / hero.svg  SQL console that types a query about me, then prints the rows
  describe.svg              my last year of contributions, printed like pandas .describe()

Standard library only. Set GITHUB_TOKEN to raise the API rate limit (the workflow does).
Run: python3 tools/build.py
"""

import datetime as dt
import json
import os
import re
import statistics
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "Dippy2003"
ROOT = Path(__file__).resolve().parent.parent

# mono palette, same as the project cards
BG, BAR, LINE = "#05070A", "#0b0f15", "#1b222c"
DIM, MID, TEXT, HI = "#6b7685", "#3a4656", "#e6edf3", "#F1F5F9"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,'Helvetica Neue',Arial,sans-serif"
CH = 0.602  # monospace advance per px of font size


def get(url, api=False):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-builder"})
    token = os.environ.get("GITHUB_TOKEN")
    if api and token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


# ---------------------------------------------------------------- data

def contributions():
    """Daily counts for the last year, from the public contribution calendar."""
    html = get(f"https://github.com/users/{USER}/contributions")
    dates = dict(re.findall(r'data-date="(\d{4}-\d\d-\d\d)" id="([^"]+)"', html))
    counts = {}
    for target, label in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        m = re.match(r"(\d+) contribution", label)
        counts[target] = int(m.group(1)) if m else 0
    days = sorted((d, counts.get(i, 0)) for d, i in dates.items())
    return days


def repos():
    data = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100", api=True))
    return [r for r in data if not r["fork"] and r["name"] != USER]


def current_streak(values):
    vals = list(values)
    if vals and vals[-1] == 0:  # today isn't over yet
        vals = vals[:-1]
    n = 0
    for v in reversed(vals):
        if not v:
            break
        n += 1
    return n


def longest_streak(values):
    best = run = 0
    for v in values:
        run = run + 1 if v else 0
        best = max(best, run)
    return best


def quantile(sorted_vals, q):
    # pandas default: linear interpolation
    pos = (len(sorted_vals) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


# ---------------------------------------------------------------- svg helpers

def text(x, y, s, fill=TEXT, size=13, weight=None, anchor=None, extra=""):
    a = f' font-weight="{weight}"' if weight else ""
    a += f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}"{a}{extra}>{s}</text>'


def frame(w, h, left, right):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{MONO}">',
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" fill="{BG}" stroke="{LINE}"/>',
        f'<rect x="0.5" y="0.5" width="{w-1}" height="36" fill="{BAR}" stroke="{LINE}"/>',
        f'<circle cx="18" cy="18.5" r="4" fill="{MID}"/><circle cx="32" cy="18.5" r="4" fill="{MID}"/><circle cx="46" cy="18.5" r="4" fill="{MID}"/>',
        text(62, 23, left, TEXT, 13, 700),
        text(w - 16, 23, right, DIM, 13, anchor="end"),
    ]


def typed(x, y, parts, start, cps, size, uid):
    """A line of text revealed left to right, as if typed. parts: [(text, colour)]."""
    plain = "".join(p for p, _ in parts)
    w = len(plain) * size * CH + 2
    dur = max(len(plain) / cps, 0.05)
    spans = "".join(f'<tspan fill="{c}">{escape(p)}</tspan>' for p, c in parts)
    steps = max(len(plain), 1)
    key_times = ";".join(f"{i/steps:.4f}" for i in range(steps + 1))
    values = ";".join(f"{i*size*CH:.1f}" for i in range(steps)) + f";{w:.1f}"
    return (
        f'<clipPath id="{uid}"><rect x="{x}" y="{y-size}" width="0" height="{size*1.5}">'
        f'<animate attributeName="width" begin="{start:.2f}s" dur="{dur:.2f}s" calcMode="discrete" '
        f'keyTimes="{key_times}" values="{values}" fill="freeze"/></rect></clipPath>'
        f'<text x="{x}" y="{y}" font-size="{size}" xml:space="preserve" clip-path="url(#{uid})">{spans}</text>'
    ), start + dur


def appear(inner, begin):
    return (
        f'<g opacity="0">{inner}<animate attributeName="opacity" from="0" to="1" '
        f'begin="{begin:.2f}s" dur="0.25s" fill="freeze"/></g>'
    )


def cursor(x, y, size, begin):
    return (
        f'<rect x="{x}" y="{y-size+2}" width="{size*CH:.1f}" height="{size}" fill="{HI}" opacity="0">'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1s" '
        f'begin="{begin:.2f}s" repeatCount="indefinite"/></rect>'
    )


# ---------------------------------------------------------------- hero

ROWS = [
    ("name", "Dipna"),
    ("role", "Data Science @ EDL (Pvt) Ltd"),
    ("focus", "data platforms · analytics · LLMs"),
    ("studying", "BSc (Hons) Data Science, SLIIT"),
    ("handle", "@Dippy2003"),
]


def hero(w, size, rows, show_panel, uid):
    out = []
    x0, lh = 24, size * 1.75
    y = 36 + lh + 10
    prompt = ("dippy=# ", DIM)
    q1 = [prompt, ("SELECT ", HI), ("key, value ", TEXT), ("FROM ", HI), ("me", TEXT)]
    q2 = [("        ", DIM), ("ORDER BY ", HI), ("relevance;", TEXT)]
    line, t = typed(x0, y, q1, 0.6, 26, size, uid + "1")
    out.append(line)
    line, t = typed(x0, y + lh, q2, t + 0.15, 26, size, uid + "2")
    out.append(line)

    # result grid
    ky = y + lh * 2.3
    kw = max(len(k) for k, _ in rows) + 3
    vw = max(len(v) for _, v in rows) + 2
    cx = x0 + kw * size * CH
    right = cx + vw * size * CH
    t += 0.35
    head = (
        text(x0 + size * CH, ky, "key", DIM, size)
        + text(cx + size * CH, ky, "value", DIM, size)
        + f'<line x1="{x0}" y1="{ky+size*0.6:.1f}" x2="{right:.1f}" y2="{ky+size*0.6:.1f}" stroke="{MID}"/>'
        + f'<line x1="{cx-size*CH/2:.1f}" y1="{ky-size:.1f}" x2="{cx-size*CH/2:.1f}" y2="{ky+lh*len(rows)+size*0.4:.1f}" stroke="{LINE}"/>'
    )
    out.append(appear(head, t))
    for i, (k, v) in enumerate(rows):
        ry = ky + lh * (i + 1)
        t += 0.18
        weight = 700 if k == "name" else None
        out.append(appear(text(x0 + size * CH, ry, k, DIM, size) + text(cx + size * CH, ry, escape(v), TEXT, size, weight), t))
    fy = ky + lh * (len(rows) + 1) + 4
    t += 0.3
    out.append(appear(text(x0, fy, f"({len(rows)} rows · 0.003 ms)", DIM, size), t))
    t += 0.3
    out.append(appear(text(x0, fy + lh, "dippy=#", DIM, size), t))
    out.append(cursor(x0 + 8 * size * CH, fy + lh, size, t))
    h = max(round(fy + lh + 22), 300)
    out = frame(w, h, "psql — dippy@github", f"github.com/{USER}") + out

    if show_panel:
        px = 720
        out.append(f'<line x1="{px}" y1="37" x2="{px}" y2="{h-1}" stroke="{LINE}"/>')
        out.append(text(px + 30, 120, "Dipna", "#f2f5f8", 64, 300, extra=f' font-family="{SANS}"'))
        out.append(text(px + 32, 152, "turning raw data into answers", "#c9d1d9", 14))
        out.append(query_plan(px + 32, 196, t))
    out.append("</svg>")
    return "\n".join(out)


def query_plan(x, y, begin):
    """A tiny EXPLAIN pipeline whose stages light up in turn: raw → clean → model → insight."""
    steps = ["raw", "clean", "model", "insight"]
    gap, bw, bh = 92, 74, 26
    g = [text(x, y - 12, "EXPLAIN ANALYZE", DIM, 11)]
    for i, s in enumerate(steps):
        bx = x + i * gap
        g.append(
            f'<rect x="{bx}" y="{y}" width="{bw}" height="{bh}" fill="{BAR}" stroke="{MID}">'
            f'<animate attributeName="stroke" values="{MID};{HI};{MID};{MID}" keyTimes="0;{i/4+0.01:.2f};{(i+1)/4:.2f};1" '
            f'calcMode="discrete" dur="4s" begin="{begin:.2f}s" repeatCount="indefinite"/></rect>'
        )
        g.append(text(bx + bw / 2, y + 17, s, TEXT, 12, anchor="middle"))
        if i:
            g.append(f'<line x1="{bx-gap+bw}" y1="{y+bh/2}" x2="{bx}" y2="{y+bh/2}" stroke="{MID}"/>')
    g.append(text(x, y + bh + 30, "cost=0.00..∞ · rows=everything worth knowing", DIM, 11))
    return "".join(g)


# ---------------------------------------------------------------- describe

def describe(days, repo_list):
    values = [c for _, c in days]
    s = sorted(values)
    total = sum(values)
    active = sum(1 for v in values if v)
    stats = [
        ("count", f"{len(values)}"),
        ("mean", f"{statistics.mean(values):.2f}"),
        ("std", f"{statistics.pstdev(values):.2f}"),
        ("min", f"{s[0]}"),
        ("25%", f"{quantile(s, .25):.0f}"),
        ("50%", f"{quantile(s, .5):.0f}"),
        ("75%", f"{quantile(s, .75):.0f}"),
        ("max", f"{s[-1]}"),
    ]
    extra = [
        ("sum", f"{total:,}"),
        ("active_days", f"{active}"),
        ("streak_now", f"{current_streak(values)}d"),
        ("streak_max", f"{longest_streak(values)}d"),
    ]

    w, h = 1128, 340
    today = days[-1][0]
    out = frame(w, h, "In [1]: dippy.contributions.describe()", f"updated {today}")

    # left: describe() output, two columns of stats
    out.append(text(24, 70, "Out[1]:", DIM, 12))
    for col, (rows, x) in enumerate(((stats, 24), (extra, 200))):
        for i, (k, v) in enumerate(rows):
            y = 100 + i * 24
            out.append(text(x, y, k, DIM, 13))
            out.append(text(x + 150, y, v, HI if k in ("sum", "max", "streak_now") else TEXT, 13, 700 if k == "sum" else None, "end"))
    out.append(text(200, 100 + 4 * 24 + 10, "dtype: int64", DIM, 11))
    out.append(text(24, 100 + 8 * 24 + 4, "Name: contributions, last 365 days", DIM, 11))

    # right: weekly histogram
    hx, hy, hw, hh = 420, 70, 684, 170
    out.append(f'<line x1="{hx-16}" y1="37" x2="{hx-16}" y2="{h-1}" stroke="{LINE}"/>')
    tail = days[-364:]
    weeks = [sum(v for _, v in tail[i:i + 7]) for i in range(0, 364, 7)]
    top = max(weeks) or 1
    bw = hw / len(weeks)
    out.append(text(hx, 60, "weekly", DIM, 11))
    out.append(text(hx + hw, 60, f"peak {top}/wk", DIM, 11, anchor="end"))
    for i, v in enumerate(weeks):
        bh = max(v / top * hh, 1.5)
        x = hx + i * bw
        fill = HI if v == top else ("#4b5a6b" if v else LINE)
        out.append(
            f'<rect x="{x+1:.1f}" y="{hy+hh}" width="{bw-2:.1f}" height="0" fill="{fill}">'
            f'<animate attributeName="height" to="{bh:.1f}" begin="{0.3+i*0.02:.2f}s" dur="0.5s" fill="freeze"/>'
            f'<animate attributeName="y" to="{hy+hh-bh:.1f}" begin="{0.3+i*0.02:.2f}s" dur="0.5s" fill="freeze"/></rect>'
        )
    out.append(f'<line x1="{hx}" y1="{hy+hh+0.5}" x2="{hx+hw}" y2="{hy+hh+0.5}" stroke="{MID}"/>')
    first = dt.date.fromisoformat(tail[0][0])
    for m in range(0, 13, 3):
        d = (first.replace(day=1) + dt.timedelta(days=32 * m)).replace(day=1)
        off = (d - first).days / 7
        if 0 <= off < len(weeks):
            out.append(text(hx + off * bw, hy + hh + 18, d.strftime("%b"), DIM, 11))

    # bottom right: languages by repo count
    langs = Counter((r["language"] or "").replace("Jupyter Notebook", "Jupyter") for r in repo_list)
    langs.pop("", None)
    top_langs = langs.most_common(5)
    n = sum(c for _, c in top_langs) or 1
    ly = 290
    out.append(text(hx, ly - 10, "value_counts(language)", DIM, 11))
    x = hx
    shades = [HI, "#b6c0cc", "#7d8896", "#4b5a6b", "#2a3441"]
    for (lang, c), shade in zip(top_langs, shades):
        seg = hw * c / n
        out.append(f'<rect x="{x:.1f}" y="{ly}" width="{seg-2:.1f}" height="8" fill="{shade}"/>')
        out.append(text(x, ly + 28, f"{escape(lang)} {c}", TEXT if shade == HI else DIM, 11))
        x += seg
    out.append("</svg>")
    return "\n".join(out)


def main():
    short = [
        ("name", "Dipna"),
        ("role", "Data Science @ EDL"),
        ("focus", "data platforms"),
        ("studying", "BSc (Hons) DS, SLIIT"),
        ("handle", "@Dippy2003"),
    ]
    (ROOT / "hero-wide.svg").write_text(hero(1128, 14, ROWS, True, "w"))
    (ROOT / "hero.svg").write_text(hero(720, 20, short, False, "m"))
    days = contributions()[-365:]
    if len(days) < 365:
        raise SystemExit(f"contribution calendar looks wrong ({len(days)} days), not writing describe.svg")
    (ROOT / "describe.svg").write_text(describe(days, repos()))
    print(f"ok: {len(days)} days, {sum(c for _, c in days)} contributions")


if __name__ == "__main__":
    main()
