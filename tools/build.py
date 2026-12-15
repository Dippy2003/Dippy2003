"""Build the animated profile SVGs.

  hero-wide.svg / hero.svg    ASCII 3D surface plot that rises out of a flat plane on load,
                              then keeps rolling; name and role animate in beside it
  stats-wide.svg / stats.svg  three cards: contributions (odometer + bars), languages
                              (ring that draws itself), streak (heatmap that fills in)

Standard library only. Set GITHUB_TOKEN to raise the API rate limit (the workflow does).
Run: python3 tools/build.py
"""

import datetime as dt
import json
import math
import os
import re
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "Dippy2003"
ROOT = Path(__file__).resolve().parent.parent

BG, PANEL, LINE = "#05070A", "#0a0e14", "#1b222c"
DIM, MID, TEXT, WHITE = "#6b7685", "#3a4656", "#c9d1d9", "#f2f5f8"
ACC, ACC2, ACC3 = "#5eead4", "#38bdf8", "#818cf8"  # mint, sky, indigo
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,'Helvetica Neue',Arial,sans-serif"
CH = 0.602  # monospace advance per px of font size

IDENTITY = {
    "name": "Dipna",
    "lines": [
        ("data science", "EDL (Pvt) Ltd"),
        ("studying", "BSc (Hons) DS · SLIIT"),
        ("building", "data platforms · LLMs"),
    ],
    "tagline": "turning raw data into answers",
}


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
    return sorted((d, counts.get(i, 0)) for d, i in dates.items())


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


# ---------------------------------------------------------------- svg helpers

def text(x, y, s, fill=TEXT, size=13, weight=None, anchor=None, extra=""):
    a = f' font-weight="{weight}"' if weight else ""
    a += f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}"{a}{extra}>{s}</text>'


def rise(inner, begin, dy=10, dur=0.6):
    """Fade in while sliding up."""
    return (
        f'<g opacity="0" transform="translate(0 {dy})">{inner}'
        f'<animate attributeName="opacity" to="1" begin="{begin:.2f}s" dur="{dur}s" fill="freeze"/>'
        f'<animateTransform attributeName="transform" type="translate" to="0 0" begin="{begin:.2f}s" '
        f'dur="{dur}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/></g>'
    )


def open_svg(w, h, defs=""):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{MONO}">',
        f"<defs>{defs}</defs>",
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="10" fill="{BG}" stroke="{LINE}"/>',
    ]


# ---------------------------------------------------------------- ascii surface

RAMP = " .,:-=+*#%@"
PEAK = 1.75  # height above which characters turn mint
LOOP, INTRO, STEP = 48, 20, 0.07  # frames in the loop, frames rising on load, seconds per frame


def surface(x, y, t):
    return (
        0.95 * math.sin(0.85 * x + t)
        + 0.75 * math.cos(0.65 * y - t)
        + 0.45 * math.sin(0.55 * (x + y) + 2 * t)
    ) * 1.7 * math.exp(-(x * x + y * y) / 60)


def project(t, amp, n, yaw=0.62, pitch=0.62, span=7.0):
    """Sample the surface on a round patch, yield (sx, sy, depth, height, light) per point."""
    cy, sy_ = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    lx, ly, lz = -0.45, 0.35, 0.82
    ll = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ll, ly / ll, lz / ll
    D, e = 22.0, 1e-3
    for i in range(n):
        x = -span + 2 * span * i / (n - 1)
        for j in range(n):
            y = -span + 2 * span * j / (n - 1)
            if x * x + y * y > span * span:
                continue
            z = amp * surface(x, y, t)
            fx = amp * (surface(x + e, y, t) - surface(x - e, y, t)) / (2 * e)
            fy = amp * (surface(x, y + e, t) - surface(x, y - e, t)) / (2 * e)
            x1 = x * cy - y * sy_
            y1 = x * sy_ + y * cy
            dep = y1 * cp - z * sp + D
            nl = math.sqrt(fx * fx + fy * fy + 1)
            lum = (-fx * lx - fy * ly + lz) / nl
            lum = max(0.0, min(1.0, lum * 0.8 + (z + 3) * 0.05))
            yield x1 / dep, (z * cp + y1 * sp) / dep, dep, z, lum


def fit(cols, rows, aspect):
    """Scale and offset that keep every frame of the loop inside the grid, centred."""
    xs, ys = [], []
    for i in range(0, LOOP, 2):
        for sx, sy, *_ in project(i * 2 * math.pi / LOOP, 1.0, 50):
            xs.append(sx)
            ys.append(sy)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    scale = min((cols - 2) / (x1 - x0), (rows - 1) / ((y1 - y0) * aspect))
    ou = (cols - (x1 - x0) * scale) / 2 - x0 * scale
    ov = (rows - (y1 - y0) * scale * aspect) / 2 + y1 * scale * aspect
    return scale, ou, ov, aspect


def render(t, amp, cols, rows, fitted):
    """Shade one frame of the surface into rows of characters. Returns (chars, height) grids."""
    scale, ou, ov, aspect = fitted
    depth = [[1e9] * cols for _ in range(rows)]
    out = [[" "] * cols for _ in range(rows)]
    hgt = [[0.0] * cols for _ in range(rows)]
    for sx, sy, dep, z, lum in project(t, amp, 180):
        u = int(ou + sx * scale)
        v = int(ov - sy * scale * aspect)
        if 0 <= u < cols and 0 <= v < rows and dep < depth[v][u]:
            depth[v][u] = dep
            out[v][u] = RAMP[1 + int(lum * (len(RAMP) - 2))]
            hgt[v][u] = z
    return out, hgt


def ascii_frames(x, y, cols, rows, fs, begin):
    """All frames as SVG groups: an intro where the plane rises, then a seamless loop.

    Neighbouring frames cross-fade instead of cutting, so the motion reads as smooth.
    Rows are trimmed and placed at their first character to keep the file small.
    """
    cw, lh = fs * CH, fs * 1.02
    width = cols * cw
    parts = []
    fitted = fit(cols, rows, CH / 1.02)

    def layer(lines, fill):
        g = []
        for r, s in enumerate(lines):
            body = s.strip()
            if not body:
                continue
            lead = len(s) - len(s.lstrip())
            g.append(
                f'<text x="{x + lead*cw:.1f}" y="{y + (r+1)*lh:.1f}" textLength="{len(body)*cw:.1f}" '
                f'xml:space="preserve">{escape(body)}</text>'
            )
        return f'<g fill="{fill}">{"".join(g)}</g>'

    def frame_rows(t, amp):
        chars, hgt = render(t, amp, cols, rows, fitted)
        hi = ["".join(c if hgt[r][k] > PEAK else " " for k, c in enumerate(chars[r])) for r in range(rows)]
        lo = ["".join(" " if hgt[r][k] > PEAK else c for k, c in enumerate(chars[r])) for r in range(rows)]
        return layer(lo, "url(#sg)") + layer(hi, ACC)

    def fade_once(at):
        return (f'<animate attributeName="opacity" values="0;1;0" begin="{at - STEP:.3f}s" '
                f'dur="{2*STEP:.3f}s"/>')

    # the flat plane that is on screen before anything moves
    parts.append(
        f'<g>{frame_rows(-INTRO * 2 * math.pi / LOOP, 0.0)}'
        f'<animate attributeName="opacity" to="0" begin="{begin:.3f}s" dur="{STEP:.3f}s" fill="freeze"/></g>'
    )
    for k in range(INTRO):
        p = (k + 1) / INTRO
        amp = 1 - (1 - p) ** 3
        t = (k + 1 - INTRO) * 2 * math.pi / LOOP
        parts.append(f'<g opacity="0">{frame_rows(t, amp)}{fade_once(begin + (k+1)*STEP)}</g>')

    loop_begin = begin + (INTRO + 1) * STEP
    dur = LOOP * STEP
    n = LOOP
    for i in range(n):
        t = i * 2 * math.pi / n
        if i == 0:
            kt, vals = [0, 1 / n, (n - 1) / n, 1], [1, 0, 0, 1]
        else:
            kt, vals = [0, (i - 1) / n, i / n, (i + 1) / n, 1], [0, 0, 1, 0, 0]
            while len(kt) > 1 and kt[1] == kt[0]:
                kt.pop(1); vals.pop(0)
            while len(kt) > 1 and kt[-1] == kt[-2]:
                kt.pop(-2); vals.pop(-2)
        anim = (
            f'<animate attributeName="opacity" values="{";".join(map(str, vals))}" '
            f'keyTimes="{";".join(f"{v:.4f}" for v in kt)}" dur="{dur:.3f}s" begin="{loop_begin:.3f}s" '
            f'repeatCount="indefinite"/>'
        )
        if i == 0:  # hand-over from the last intro frame
            anim = (f'<animate attributeName="opacity" values="0;1" begin="{loop_begin - STEP:.3f}s" '
                    f'dur="{STEP:.3f}s" fill="freeze"/>') + anim
        parts.append(f'<g opacity="0">{frame_rows(t, 1.0)}{anim}</g>')
    return f'<g font-size="{fs}" lengthAdjust="spacing">{"".join(parts)}</g>', width, (rows + 1) * lh


def identity_block(x, y, name_size, t0):
    g = []
    # name rises into view from behind a mask, then a mint rule draws under it
    g.append(
        f'<clipPath id="nm"><rect x="{x-10}" y="{y - name_size}" width="{name_size*4}" height="{name_size*1.25:.0f}"/></clipPath>'
        f'<g clip-path="url(#nm)"><g transform="translate(0 {name_size})">'
        f'<text x="{x}" y="{y}" fill="{WHITE}" font-size="{name_size}" font-weight="300" font-family="{SANS}" '
        f'letter-spacing="-1">{IDENTITY["name"]}</text>'
        f'<animateTransform attributeName="transform" type="translate" to="0 0" begin="{t0:.2f}s" dur="0.9s" '
        f'fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/></g></g>'
        f'<rect x="{x+4}" y="{y + 16}" width="0" height="3" fill="{ACC}">'
        f'<animate attributeName="width" to="56" begin="{t0+0.6:.2f}s" dur="0.6s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/></rect>'
    )
    yy = y + name_size * 0.62 + 14
    g.append(rise(text(x + 2, yy, IDENTITY["tagline"], ACC, 15), t0 + 0.5))
    # little key/value table
    for i, (k, v) in enumerate(IDENTITY["lines"]):
        ly = yy + 48 + i * 30
        g.append(rise(
            text(x + 2, ly, k.upper(), DIM, 11, extra=' letter-spacing="1.5"')
            + text(x + 132, ly, escape(v), TEXT, 14), t0 + 0.75 + i * 0.12))
    return "".join(g)


def hero_wide():
    w, h = 1128, 440
    defs = (
        f'<linearGradient id="sg" x1="0" y1="0" x2="0" y2="{h}" gradientUnits="userSpaceOnUse">'
        f'<stop offset="0" stop-color="{ACC2}"/><stop offset="0.55" stop-color="{ACC3}" stop-opacity="0.85"/>'
        f'<stop offset="1" stop-color="{MID}"/></linearGradient>'
    )
    out = open_svg(w, h, defs)
    art, aw, ah = ascii_frames(466, 46, 104, 37, 10, 0.4)
    out.append(art)
    out.append(identity_block(44, 168, 92, 0.6))
    out += hud(w, h, 2.6)
    out.append("</svg>")
    return "\n".join(out)


def hero_narrow():
    w, h = 720, 790
    defs = (
        f'<linearGradient id="sg" x1="0" y1="0" x2="0" y2="440" gradientUnits="userSpaceOnUse">'
        f'<stop offset="0" stop-color="{ACC2}"/><stop offset="0.55" stop-color="{ACC3}" stop-opacity="0.85"/>'
        f'<stop offset="1" stop-color="{MID}"/></linearGradient>'
    )
    out = open_svg(w, h, defs)
    art, aw, ah = ascii_frames(30, 52, 98, 38, 11, 0.4)
    out.append(art)
    out.append(identity_block(44, 580, 84, 0.6))
    out += hud(w, h, 2.6, narrow=True)
    out.append("</svg>")
    return "\n".join(out)


def hud(w, h, t0, narrow=False):
    g = []
    g.append(rise(text(24, 32, "~/dippy2003", DIM, 12), t0))
    g.append(rise(text(w - 24, 32, "f(x,y,t) = sin(.85x+t) + cos(.65y−t) + …", DIM, 12, anchor="end"), t0 + 0.1))
    if not narrow:
        g.append(rise(text(w - 24, h - 22, f"github.com/{USER}", DIM, 12, anchor="end"), t0 + 0.2))
    # a live dot so it reads as "running"
    g.append(
        f'<circle cx="{w - 24 - 8 if narrow else 30}" cy="{h - 26}" r="4" fill="{ACC}" opacity="0">'
        f'<animate attributeName="opacity" values="1;0.25;1" dur="1.6s" begin="{t0:.2f}s" repeatCount="indefinite"/></circle>'
    )
    if not narrow:
        g.append(rise(text(42, h - 22, f"rendering live · {LOOP} frames", DIM, 12), t0 + 0.2))
    return g


# ---------------------------------------------------------------- stat cards

def card(x, y, w, h, title, idx, t0):
    return (
        f'<rect x="{x+0.5}" y="{y+0.5}" width="{w-1}" height="{h-1}" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
        + rise(text(x + 20, y + 30, title, DIM, 11, extra=' letter-spacing="2"')
               + text(x + w - 20, y + 30, f"0{idx}", MID, 11, anchor="end"), t0, dy=4)
    )


def odometer(x, y, number, size, t0, uid, color=WHITE):
    """Each digit rolls up through 0-9 a couple of times before landing."""
    s = f"{number:,}"
    cw, lh = size * 0.62, size * 1.1
    g = [f'<clipPath id="{uid}"><rect x="{x-2}" y="{y-size*0.95:.1f}" width="{len(s)*cw+6:.1f}" height="{size*1.08:.1f}"/></clipPath>',
         f'<g clip-path="url(#{uid})" font-size="{size}" font-weight="700" fill="{color}">']
    for i, ch in enumerate(s):
        cx = x + i * cw
        if not ch.isdigit():
            g.append(text(cx, y, ch, color, size, 700))
            continue
        d = int(ch)
        stack = list(range(10)) * 2 + list(range(d + 1))
        col = "".join(text(cx, y + k * lh, str(n), color, size, 700) for k, n in enumerate(stack))
        end = -(len(stack) - 1) * lh
        g.append(
            f'<g transform="translate(0 0)">{col}'
            f'<animateTransform attributeName="transform" type="translate" from="0 0" to="0 {end:.1f}" '
            f'begin="{t0 + i*0.08:.2f}s" dur="{1.6 + i*0.12:.2f}s" fill="freeze" calcMode="spline" '
            f'keyTimes="0;1" keySplines="0.15 0.6 0.1 1"/></g>'
        )
    g.append("</g>")
    return "".join(g)


def bars(x, y, w, h, values, t0, color=ACC):
    top = max(values) or 1
    bw = w / len(values)
    g = []
    for i, v in enumerate(values):
        bh = max(v / top * h, 2)
        fill = color if v == top else ("#2f4b55" if v else LINE)
        b = t0 + i * 0.025
        g.append(
            f'<rect x="{x + i*bw + 1:.1f}" y="{y+h}" width="{bw-2:.1f}" height="0" rx="1" fill="{fill}">'
            f'<animate attributeName="height" to="{bh:.1f}" begin="{b:.2f}s" dur="0.6s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/>'
            f'<animate attributeName="y" to="{y+h-bh:.1f}" begin="{b:.2f}s" dur="0.6s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/></rect>'
        )
    return "".join(g)


def card_contrib(x, y, w, h, days, t0):
    values = [c for _, c in days]
    total = sum(values)
    tail = days[-364:]
    weeks = [sum(v for _, v in tail[i:i + 7]) for i in range(0, 364, 7)]
    g = [card(x, y, w, h, "CONTRIBUTIONS", 1, t0)]
    g.append(odometer(x + 20, y + 98, total, 52, t0 + 0.2, "od1"))
    g.append(rise(text(x + 22, y + 124, f"last 365 days · {sum(1 for v in values if v)} active", DIM, 12), t0 + 0.6))
    g.append(bars(x + 20, y + 150, w - 40, h - 184, weeks, t0 + 0.4))
    g.append(rise(text(x + 20, y + h - 16, "52 weeks", MID, 10) + text(x + w - 20, y + h - 16, f"peak {max(weeks)}/wk", ACC, 10, anchor="end"), t0 + 1.5))
    return "".join(g)


def card_langs(x, y, w, h, repo_list, t0):
    langs = Counter((r["language"] or "").replace("Jupyter Notebook", "Jupyter") for r in repo_list)
    langs.pop("", None)
    top = langs.most_common(4)
    other = sum(langs.values()) - sum(c for _, c in top)
    if other:
        top.append(("other", other))
    total = sum(c for _, c in top) or 1
    colors = [ACC, ACC2, ACC3, "#4b5a6b", "#2a3441"]
    g = [card(x, y, w, h, "LANGUAGES", 2, t0)]
    cx, cy, r = x + 92, y + 20 + h / 2, 58
    circ = 2 * math.pi * r
    g.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{LINE}" stroke-width="14"/>')
    start = 0.0
    for i, ((name, c), col) in enumerate(zip(top, colors)):
        seg = circ * c / total
        b = t0 + 0.3 + i * 0.25
        g.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="14" '
            f'stroke-dasharray="0 {circ:.1f}" stroke-dashoffset="{-start:.1f}" transform="rotate(-90 {cx} {cy})">'
            f'<animate attributeName="stroke-dasharray" to="{max(seg-3,1):.1f} {circ:.1f}" begin="{b:.2f}s" dur="0.5s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.3 0.7 0.3 1"/></circle>'
        )
        start += seg
        ly = y + 92 + i * 28
        g.append(rise(
            f'<rect x="{x+182}" y="{ly-9}" width="9" height="9" rx="2" fill="{col}"/>'
            + text(x + 198, ly, escape(name), TEXT if i == 0 else DIM, 13, 700 if i == 0 else None)
            + text(x + w - 20, ly, f"{100*c/total:.0f}%", TEXT if i == 0 else DIM, 13, anchor="end"), b))
    lead = top[0]
    g.append(rise(text(cx, cy + 2, f"{100*lead[1]/total:.0f}%", WHITE, 22, 700, "middle")
                  + text(cx, cy + 20, escape(lead[0].lower()), DIM, 11, anchor="middle"), t0 + 1.2))
    g.append(rise(text(x + 20, y + h - 16, f"{len(repo_list)} public repos", MID, 10), t0 + 1.5))
    return "".join(g)


def card_streak(x, y, w, h, days, t0):
    values = [c for _, c in days]
    now, best = current_streak(values), longest_streak(values)
    g = [card(x, y, w, h, "STREAK", 3, t0)]
    g.append(odometer(x + 20, y + 98, now, 52, t0 + 0.3, "od3"))
    nx = x + 24 + len(str(now)) * 52 * 0.62
    g.append(rise(text(nx, y + 98, "days", DIM, 16), t0 + 1.0))
    g.append(rise(text(x + 22, y + 124, f"current · longest {best}d · best day {max(values)}", DIM, 12), t0 + 0.7))
    # last 16 weeks as a heatmap, filling in column by column
    weeks = 26 if w > 500 else 16
    tail = days[-weeks * 7:]
    nz = sorted(c for _, c in tail if c) or [1]
    q1, q2, q3 = (nz[int(len(nz) * f)] for f in (0.25, 0.5, 0.75))
    gap = (w - 40) / weeks
    cell = min(gap - 3, (h - 184) / 7 - 3)
    for k, (_, c) in enumerate(tail):
        col, row = divmod(k, 7)
        fill = LINE if c == 0 else "#1f3d44" if c < q1 else "#2f6b6b" if c < q2 else "#44b3a3" if c < q3 else ACC
        b = t0 + 0.5 + col * 0.05 + row * 0.015
        g.append(
            f'<rect x="{x + 20 + col*gap:.1f}" y="{y + 148 + row*(cell+3):.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2" fill="{fill}" opacity="0">'
            f'<animate attributeName="opacity" to="1" begin="{b:.2f}s" dur="0.3s" fill="freeze"/></rect>'
        )
    g.append(rise(text(x + 20, y + h - 16, f"{weeks} weeks", MID, 10) + text(x + w - 20, y + h - 16, "less ▪ more", MID, 10, anchor="end"), t0 + 1.5))
    return "".join(g)


def stats(days, repo_list, narrow=False):
    if narrow:
        w, gap = 720, 16
        hs = (300, 250, 300)
        h = sum(hs) + gap * 4
        out = open_svg(w, h)
        cw = w - 2 * gap
        out.append(card_contrib(gap, gap, cw, hs[0], days, 0.2))
        out.append(card_langs(gap, gap * 2 + hs[0], cw, hs[1], repo_list, 0.5))
        out.append(card_streak(gap, gap * 3 + hs[0] + hs[1], cw, hs[2], days, 0.8))
    else:
        w, h, gap = 1128, 330, 16
        out = open_svg(w, h)
        cw = (w - gap * 4) / 3
        out.append(card_contrib(gap, gap, cw, h - 2 * gap, days, 0.2))
        out.append(card_langs(gap * 2 + cw, gap, cw, h - 2 * gap, repo_list, 0.5))
        out.append(card_streak(gap * 3 + cw * 2, gap, cw, h - 2 * gap, days, 0.8))
    out.append("</svg>")
    return "\n".join(out)


def ascii_safe(svg):
    return "".join(c if ord(c) < 128 else f"&#{ord(c)};" for c in svg)


def main():
    (ROOT / "hero-wide.svg").write_text(ascii_safe(hero_wide()))
    (ROOT / "hero.svg").write_text(ascii_safe(hero_narrow()))
    days = contributions()[-365:]
    if len(days) < 365:
        raise SystemExit(f"contribution calendar looks wrong ({len(days)} days), not writing stats")
    rl = repos()
    (ROOT / "stats-wide.svg").write_text(ascii_safe(stats(days, rl)))
    (ROOT / "stats.svg").write_text(ascii_safe(stats(days, rl, narrow=True)))
    print(f"ok: {len(days)} days, {sum(c for _, c in days)} contributions, {len(rl)} repos")


if __name__ == "__main__":
    main()
