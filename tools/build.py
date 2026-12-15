"""Build the animated profile SVGs.

  hero-wide.svg / hero.svg    terminal window: rippling ASCII surface, about, a contribution
                              timeline that draws itself, and a prompt that types itself
  icons/*.svg                 link buttons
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
    "name": "Dipna Wijesinghe",
    "about": [
        "Data science at EDL (Pvt) Ltd.",
        "BSc (Hons) Data Science, SLIIT.",
        "Building data platforms and LLM tools.",
    ],
    "stack": "python · sql · power bi · llms",
    "prompt": 'dipna.now()  # "shipping data platforms at EDL"',
}

LINKS = [
    ("web", "https://dipnaportfolio.vercel.app/", "Portfolio"),
    ("linkedin", "https://www.linkedin.com/in/dipna-wijesinghe-50401a396/", "LinkedIn"),
    ("x", "https://x.com/dippy_w", "X"),
]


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
LOOP = 32  # frames sampled when fitting the surface into its box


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


def ascii_wave(x, y, cols, rows, fs, begin):
    """The surface drawn once, then moved with smooth transforms only.

    On load each row unfolds from the middle line into place. After that every row
    bobs on a sine wave with its own phase, so ripples run across the surface, while
    the colours flow sideways through it. No frame swapping, so it stays smooth.
    """
    cw, lh = fs * CH, fs * 1.02
    width = cols * cw
    fitted = fit(cols, rows, CH / 1.02)
    chars, hgt = render(0.9, 1.0, cols, rows, fitted)
    mid = y + rows * lh / 2
    filled = [r for r in range(rows) if "".join(chars[r]).strip()]
    first, last = filled[0], filled[-1]

    def row_text(line, ry):
        body = line.strip()
        if not body:
            return ""
        lead = len(line) - len(line.lstrip())
        return (f'<text x="{x + lead*cw:.1f}" y="{ry:.1f}" textLength="{len(body)*cw:.1f}" '
                f'xml:space="preserve">{escape(body)}</text>')

    steps = 16
    wave_dur = 4.8
    out = []
    for r in filled:
        ry = y + (r + 1) * lh
        lo = "".join(" " if hgt[r][k] > PEAK else c for k, c in enumerate(chars[r]))
        hi = "".join(c if hgt[r][k] > PEAK else " " for k, c in enumerate(chars[r]))
        depth = (r - first) / max(last - first, 1)  # 0 = far edge, 1 = near edge
        opacity = 1 - depth * 0.45
        phase = r * 0.42
        amp = 2.2 + 1.6 * math.sin(r * 0.21)
        vals = ";".join(f"0 {amp * math.sin(2*math.pi*k/steps + phase):.2f}" for k in range(steps + 1))
        start = begin + abs(ry - mid) / (rows * lh) * 0.9
        out.append(
            # outer group: unfold from the middle line on load
            f'<g opacity="0" transform="translate(0 {mid - ry:.1f})">'
            f'<animate attributeName="opacity" to="{opacity:.2f}" begin="{start:.2f}s" dur="0.5s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" to="0 0" begin="{start:.2f}s" '
            f'dur="1.1s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.16 1 0.3 1"/>'
            # inner group: the endless ripple
            f'<g><animateTransform attributeName="transform" type="translate" values="{vals}" '
            f'dur="{wave_dur}s" begin="{begin + 1.4:.2f}s" repeatCount="indefinite"/>'
            f'<g fill="url(#flow)">{row_text(lo, ry)}</g><g fill="{ACC}">{row_text(hi, ry)}</g></g></g>'
        )
    defs = (
        f'<linearGradient id="flow" x1="{x:.0f}" y1="0" x2="{x + width:.0f}" y2="0" gradientUnits="userSpaceOnUse" spreadMethod="repeat">'
        f'<stop offset="0" stop-color="{ACC3}"/><stop offset="0.3" stop-color="{ACC2}"/>'
        f'<stop offset="0.5" stop-color="#7dd3c0"/><stop offset="0.7" stop-color="{ACC2}"/>'
        f'<stop offset="1" stop-color="{ACC3}"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="{width:.0f} 0" '
        f'dur="7s" begin="{begin:.2f}s" repeatCount="indefinite"/></linearGradient>'
    )
    return defs, f'<g font-size="{fs}">{"".join(out)}</g>'


def smooth_path(pts):
    """Catmull-Rom through the points, as cubic Bezier segments."""
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d


def timeline(x, y, w, h, days, t0):
    """Weekly contributions as a smooth area chart that draws itself left to right."""
    tail = days[-364:]
    weeks = [sum(v for _, v in tail[i:i + 7]) for i in range(0, 364, 7)]
    # light smoothing for the line; the peak label still uses the raw weeks
    sm = [(weeks[max(i-1, 0)] + 2 * weeks[i] + weeks[min(i+1, len(weeks)-1)]) / 4 for i in range(len(weeks))]
    top = max(sm) or 1
    pad = 12
    # square-root scale so quiet weeks still show some shape next to the peak
    pts = [(x + pad + i * (w - 2 * pad) / (len(weeks) - 1),
            y + h - pad - math.sqrt(v / top) * (h - 2 * pad)) for i, v in enumerate(sm)]
    line = smooth_path(pts)
    area = line + f" L{pts[-1][0]:.1f},{y+h-pad} L{pts[0][0]:.1f},{y+h-pad} Z"
    peak = max(range(len(weeks)), key=weeks.__getitem__)
    px, py = pts[peak]
    g = [
        f'<linearGradient id="ar" x1="0" y1="{y}" x2="0" y2="{y+h}" gradientUnits="userSpaceOnUse">'
        f'<stop offset="0" stop-color="{ACC}" stop-opacity="0.35"/><stop offset="1" stop-color="{ACC}" stop-opacity="0"/></linearGradient>',
        f'<clipPath id="rv"><rect x="{x}" y="{y}" width="0" height="{h}">'
        f'<animate attributeName="width" to="{w}" begin="{t0:.2f}s" dur="2s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.4 0 0.2 1"/></rect></clipPath>',
        f'<rect x="{x+0.5}" y="{y+0.5}" width="{w-1}" height="{h-1}" rx="6" fill="{BG}" stroke="{LINE}"/>',
    ]
    for k in range(1, 4):  # faint guide lines
        gy = y + pad + k * (h - 2 * pad) / 4
        g.append(f'<line x1="{x+pad}" y1="{gy:.1f}" x2="{x+w-pad}" y2="{gy:.1f}" stroke="{LINE}" stroke-dasharray="2 4"/>')
    g.append(f'<g clip-path="url(#rv)"><path d="{area}" fill="url(#ar)"/>'
             f'<path d="{line}" fill="none" stroke="{ACC}" stroke-width="1.8" stroke-linejoin="round"/></g>')
    g.append(
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="{ACC}" opacity="0">'
        f'<animate attributeName="opacity" to="1" begin="{t0 + 2:.2f}s" dur="0.3s" fill="freeze"/></circle>'
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="none" stroke="{ACC}" opacity="0">'
        f'<animate attributeName="r" values="4;13" dur="2s" begin="{t0 + 2.1:.2f}s" repeatCount="indefinite" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/>'
        f'<animate attributeName="opacity" values="0.8;0" dur="2s" begin="{t0 + 2.1:.2f}s" repeatCount="indefinite"/></circle>'
    )
    anchor = "end" if px > x + w * 0.7 else "start"
    lx = px - 10 if anchor == "end" else px + 10
    g.append(rise(text(lx, py + 4, f"peak · {weeks[peak]}/wk", ACC, 11, anchor=anchor), t0 + 2.1, dy=4))
    return "".join(g), sum(v for _, v in days)


def typed_line(x, y, s, size, begin, cps=28):
    n = len(s)
    dur = n / cps
    w = n * size * CH
    kt = ";".join(f"{k/n:.4f}" for k in range(n + 1))
    vals = ";".join(f"{k*size*CH:.1f}" for k in range(n)) + f";{w+2:.1f}"
    return (
        f'<clipPath id="tp"><rect x="{x}" y="{y-size}" width="0" height="{size*1.5}">'
        f'<animate attributeName="width" begin="{begin:.2f}s" dur="{dur:.2f}s" calcMode="discrete" keyTimes="{kt}" values="{vals}" fill="freeze"/>'
        f'</rect></clipPath>'
        f'<text x="{x}" y="{y}" fill="{TEXT}" font-size="{size}" xml:space="preserve" clip-path="url(#tp)">{escape(s)}</text>'
        f'<rect x="{x}" y="{y-size+2}" width="{size*CH*0.9:.1f}" height="{size}" fill="{ACC}" opacity="0">'
        f'<animate attributeName="x" begin="{begin:.2f}s" dur="{dur:.2f}s" calcMode="discrete" keyTimes="{kt}" '
        f'values="{";".join(f"{x + k*size*CH:.1f}" for k in range(n + 1))}" fill="freeze"/>'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1s" begin="{begin:.2f}s" repeatCount="indefinite"/></rect>'
    )


def hero(days, narrow=False):
    """One terminal window: name + rippling surface, about + timeline, and a prompt."""
    if narrow:
        w = 720
        L = dict(panel=(24, 64, 672, 752), name=(360, 104), art=(60, 116, 90, 26, 9.5), stack=(360, 404),
                 div=("h", 428), about=(48, 462), chart=(48, 606, 624, 150), chart_head=590, foot=780, prompt=864)
    else:
        w = 1128
        L = dict(panel=(24, 64, 1080, 376), name=(272, 108), art=(50, 122, 80, 27, 9.2), stack=(272, 414),
                 div=("v", 528), about=(568, 108), chart=(568, 262, 512, 132), chart_head=244, foot=416, prompt=478)
    px_, py_, pw, ph = L["panel"]
    h = L["prompt"] + 52
    art_defs, art = ascii_wave(*L["art"], 0.3)
    out = open_svg(w, h, art_defs)
    out[2] = f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="{PANEL}" stroke="{LINE}"/>'
    # window chrome
    out.append(f'<path d="M1,44 H{w-1}" stroke="{LINE}"/>')
    for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        out.append(f'<circle cx="{24 + i*20}" cy="22" r="6" fill="{c}" opacity="0.85"/>')
    out.append(text(w / 2, 27, f"~/{USER}", DIM, 13, anchor="middle"))
    # inner panel
    out.append(f'<rect x="{px_+0.5}" y="{py_+0.5}" width="{pw-1}" height="{ph-1}" rx="10" fill="{BG}" stroke="{LINE}"/>')
    nx, ny = L["name"]
    out.append(rise(text(nx, ny, IDENTITY["name"], WHITE, 20, 700, "middle"), 0.2))
    out.append(art)
    sx, sy = L["stack"]
    out.append(rise(text(sx, sy, escape(IDENTITY["stack"]), DIM, 12, anchor="middle"), 1.3))
    kind, pos = L["div"]
    if kind == "v":
        out.append(f'<line x1="{pos}" y1="{py_+28}" x2="{pos}" y2="{py_+ph-28}" stroke="{LINE}"/>')
    else:
        out.append(f'<line x1="{px_+24}" y1="{pos}" x2="{px_+pw-24}" y2="{pos}" stroke="{LINE}"/>')
    ax, ay = L["about"]
    cx, cy, cw, chh = L["chart"]
    out.append(rise(text(ax, ay, "About", WHITE, 15, 700), 0.5))
    for i, line in enumerate(IDENTITY["about"]):
        out.append(rise(text(ax, ay + 32 + i * 26, escape(line), TEXT, 14), 0.65 + i * 0.12))
    if kind == "v":
        out.append(f'<line x1="{ax}" y1="{ay + 108}" x2="{cx+cw}" y2="{ay + 108}" stroke="{LINE}"/>')
    chart, total = timeline(cx, cy, cw, chh, days, 1.1)
    out.append(rise(text(cx, L["chart_head"], "Contributions", WHITE, 15, 700)
                    + text(cx + cw, L["chart_head"], f"{total:,} this year", DIM, 13, anchor="end"), 0.9))
    out.append(chart)
    out.append(rise(text(cx, L["foot"], "52 weeks · square-root scale", MID, 11)
                    + text(cx + cw, L["foot"], "updated daily", MID, 11, anchor="end"), 1.6))
    # prompt bar
    pr = L["prompt"]
    out.append(f'<rect x="{px_+0.5}" y="{pr-30.5}" width="{pw-1}" height="44" rx="8" fill="{BG}" stroke="{LINE}"/>')
    out.append(text(px_ + 22, pr, "&gt;", ACC, 15, 700))
    out.append(typed_line(px_ + 46, pr, IDENTITY["prompt"], 14, 2.2))
    out.append("</svg>")
    return "\n".join(out)


ICONS = {
    # 20x20 glyphs drawn on a 0..20 grid
    "web": '<circle cx="10" cy="10" r="8" fill="none" stroke="{c}" stroke-width="1.5"/>'
           '<ellipse cx="10" cy="10" rx="3.6" ry="8" fill="none" stroke="{c}" stroke-width="1.5"/>'
           '<path d="M2.5 7.5 H17.5 M2.5 12.5 H17.5" stroke="{c}" stroke-width="1.5"/>',
    "linkedin": '<text x="10" y="15" fill="{c}" font-size="15" font-weight="700" text-anchor="middle" '
                'font-family="-apple-system,Helvetica,Arial,sans-serif">in</text>',
    "x": '<path d="M3 3 L17 17 M17 3 L3 17" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
}


def icon_button(kind, delay):
    s = 52
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 {s} {s}">'
        f'<rect x="0.5" y="0.5" width="{s-1}" height="{s-1}" rx="10" fill="{PANEL}" stroke="{LINE}"/>'
        f'<g opacity="0" transform="translate(16 20)">{ICONS[kind].format(c=TEXT)}'
        f'<animate attributeName="opacity" to="1" begin="{delay:.2f}s" dur="0.5s" fill="freeze"/>'
        f'<animateTransform attributeName="transform" type="translate" to="16 16" begin="{delay:.2f}s" dur="0.6s" '
        f'fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/></g></svg>'
    )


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
    days = contributions()[-365:]
    if len(days) < 365:
        raise SystemExit(f"contribution calendar looks wrong ({len(days)} days), not writing")
    rl = repos()
    (ROOT / "hero-wide.svg").write_text(ascii_safe(hero(days)))
    (ROOT / "hero.svg").write_text(ascii_safe(hero(days, narrow=True)))
    (ROOT / "stats-wide.svg").write_text(ascii_safe(stats(days, rl)))
    (ROOT / "stats.svg").write_text(ascii_safe(stats(days, rl, narrow=True)))
    (ROOT / "icons").mkdir(exist_ok=True)
    for i, (kind, _, _) in enumerate(LINKS):
        (ROOT / "icons" / f"{kind}.svg").write_text(icon_button(kind, 0.3 + i * 0.12))
    print(f"ok: {len(days)} days, {sum(c for _, c in days)} contributions, {len(rl)} repos")


if __name__ == "__main__":
    main()
