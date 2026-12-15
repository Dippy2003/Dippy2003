"""Add load-in animation to the project cards.

Reads the static cards in tools/cards-src/, writes animated ones to cards/.
Each card builds itself up when the page loads, then settles into a calm loop.
Run: python3 tools/animate_cards.py
"""

import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "tools" / "cards-src", ROOT / "cards"

ACC = "#5eead4"  # mint, same as the hero
EASE = 'calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"'
EASE2 = 'calcMode="spline" keyTimes="0;0.5;1" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"'


def attr(line, name):
    m = re.search(rf'\b{name}="([^"]*)"', line)
    return m.group(1) if m else None


def num(line, name):
    v = attr(line, name)
    return float(v) if v is not None else None


def fade(line, at, dur=0.45, dy=0):
    """Wrap one element so it fades (and optionally slides) in."""
    if dy:
        return (f'<g opacity="0" transform="translate(0 {dy})">{line}'
                f'<animate attributeName="opacity" to="1" begin="{at:.2f}s" dur="{dur}s" fill="freeze"/>'
                f'<animateTransform attributeName="transform" type="translate" to="0 0" begin="{at:.2f}s" '
                f'dur="{dur + 0.2:.2f}s" fill="freeze" {EASE}/></g>')
    return (f'<g opacity="0">{line}<animate attributeName="opacity" to="1" begin="{at:.2f}s" '
            f'dur="{dur}s" fill="freeze"/></g>')


def slide(line, at, dx):
    return (f'<g opacity="0" transform="translate({dx} 0)">{line}'
            f'<animate attributeName="opacity" to="1" begin="{at:.2f}s" dur="0.4s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" to="0 0" begin="{at:.2f}s" '
            f'dur="0.7s" fill="freeze" {EASE}/></g>')


def grow_width(line, at, dur=0.7):
    w = attr(line, "width")
    line = line.replace(f'width="{w}"', 'width="0"', 1)
    return line.replace("/>", f'><animate attributeName="width" to="{w}" begin="{at:.2f}s" dur="{dur}s" fill="freeze" {EASE}/></rect>', 1)


def draw(line, at, dur=1.2, tag=None):
    """Draw a stroke from start to end (works on line, rect, circle, polyline)."""
    tag = tag or re.match(r"<(\w+)", line).group(1)
    line = re.sub(r'\s*stroke-dasharray="[^"]*"', "", line)
    line = re.sub(r"<animate[^>]*/>", "", line)
    line = re.sub(rf"(/>|></{tag}>)$", "", line.strip())
    return (f'{line} pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">'
            f'<animate attributeName="stroke-dashoffset" to="0" begin="{at:.2f}s" dur="{dur}s" fill="freeze" {EASE}/></{tag}>')


def pop_opacity(line, at, dur=0.4):
    """Fade an element in to the opacity it already has."""
    tag = re.match(r"<(\w+)", line).group(1)
    op = attr(line, "opacity")
    if op:
        line = line.replace(f'opacity="{op}"', 'opacity="0"', 1)
    else:
        op = "1"
        line = line.replace(f"<{tag} ", f'<{tag} opacity="0" ', 1)
    return line.replace("/>", f'><animate attributeName="opacity" to="{op}" begin="{at:.2f}s" dur="{dur}s" fill="freeze"/></{tag}>', 1)


# ---------------------------------------------------------------- per card

def gemma(i, line, ctx):
    y, x, fill = num(line, "y"), num(line, "x"), attr(line, "fill")
    if line.startswith("<rect") and attr(line, "height") == "14":
        # layer cells light up from L0 at the bottom to L18 at the top, like a forward pass
        row = (197 - y) / 17
        return pop_opacity(line, 0.3 + row * 0.07 + (x - 24) / 27 * 0.012)
    if line.startswith("<rect") and attr(line, "height") == "3":
        # scan bar: wait for the pass to finish, then sweep the layers, eased at both ends
        return (f'<rect x="20" y="214" width="276" height="3" fill="{ACC}" opacity="0">'
                f'<animate attributeName="opacity" to="0.8" begin="1.3s" dur="0.3s" fill="freeze"/>'
                f'<animate attributeName="y" values="214;44;214" dur="6s" begin="1.3s" repeatCount="indefinite" {EASE2}/></rect>')
    if line.startswith("<rect") and x == 432 and fill != "#141b24":
        ctx["bar"] = ctx.get("bar", 0) + 1
        return grow_width(line, 1.0 + ctx["bar"] * 0.15, 0.9)
    if line.startswith("<text") and x == 530:
        return fade(line, 1.4 + ctx.get("bar", 0) * 0.15)
    if line.startswith("<text") and x == 372 and y and 70 < y < 180:
        return fade(line, 0.9 + (y - 84) / 30 * 0.15, dy=6)
    if 'stroke="' in line and x == 372:
        return draw(line, 1.6, 0.9)
    if line.startswith("<text") and x == 382:
        return fade(line, 2.1)
    return fade(line, 0.25)


def karatpos(i, line, ctx):
    y, x = num(line, "y"), num(line, "x")
    if line.startswith("<polyline"):
        # sparkline: draw on load, then redraw gently every few seconds
        line = re.sub(r"<animate[^>]*/>", "", line)
        return line.replace(
            "</polyline>",
            '<animate attributeName="stroke-dashoffset" values="300;0;0" keyTimes="0;0.45;1" dur="5s" begin="0.4s" '
            'repeatCount="indefinite" calcMode="spline" keySplines="0.3 0.7 0.3 1;0 0 1 1"/></polyline>')
    if line.startswith("<rect") and attr(line, "width") == "7":
        # QR modules appear in a diagonal wipe
        d = (x - 316) + (y - 28)
        return pop_opacity(line, 0.5 + d / 7 * 0.025, 0.25)
    if line.startswith("<rect") and x == 308 and attr(line, "height") == "135":
        # QR background, then a scan line that keeps sweeping it
        return (fade(line, 0.4) +
                f'<rect x="308" y="20" width="135" height="2" fill="{ACC}" opacity="0">'
                f'<animate attributeName="opacity" values="0;0.9;0.9;0" keyTimes="0;0.1;0.9;1" dur="2.6s" begin="1.8s" repeatCount="indefinite"/>'
                f'<animate attributeName="y" values="20;153" dur="2.6s" begin="1.8s" repeatCount="indefinite" calcMode="spline" keyTimes="0;1" keySplines="0.45 0 0.55 1"/></rect>')
    if line.startswith("<rect") and x == 308 and attr(line, "height") == "30":
        # checkout button: fades in, then breathes
        return fade(line.replace("/>", '><animate attributeName="opacity" values="1;0.75;1" dur="2.4s" begin="2.2s" repeatCount="indefinite" ' + EASE2 + '/></rect>'), 1.9)
    if line.startswith("<text") and y in (136, 160, 184):
        # receipt lines print one after another
        return fade(line, 0.7 + (y - 136) / 24 * 0.25, dy=5)
    if line.startswith("<line") and x is None and attr(line, "x1") == "36":
        y1 = float(attr(line, "y1"))
        return draw(line, 0.8 + (y1 - 144) / 24 * 0.25, 0.5)
    if line.startswith("<text") and y == 222:
        return fade(line, 1.6, dy=6)
    if line.startswith("<text") and y == 62:
        return fade(line, 0.3, dy=8)
    return fade(line, 0.2)


def football(i, line, ctx):
    rnd = ctx.setdefault("rnd", random.Random(8))
    if line.startswith(("<rect", "<line", "<circle")) and 'stroke="#1f3a2a"' in line:
        return draw(line, 0.2, 1.1)
    if line.startswith("<circle") and attr(line, "r") == "4.5":
        k = ctx["p"] = ctx.get("p", 0) + 1
        hot = attr(line, "fill") != "#4b5a6b"
        if hot:
            line = line.replace('fill="#F1F5F9"', f'fill="{ACC}"')
        # pop in, then drift around their position
        r = "4.5"
        line = line.replace(f'r="{r}"', 'r="0"').replace(
            "/>", f'><animate attributeName="r" to="{r}" begin="{0.6 + k*0.06:.2f}s" dur="0.4s" fill="freeze" {EASE}/></circle>')
        if hot:
            return line
        pts = [(rnd.uniform(-7, 7), rnd.uniform(-5, 5)) for _ in range(3)]
        vals = ";".join(f"{a:.1f} {b:.1f}" for a, b in [(0, 0)] + pts + [(0, 0)])
        return (f'<g>{line}<animateTransform attributeName="transform" type="translate" values="{vals}" '
                f'dur="{rnd.uniform(7, 10):.1f}s" begin="1.4s" repeatCount="indefinite" calcMode="spline" '
                f'keyTimes="0;0.25;0.5;0.75;1" keySplines="0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1"/></g>')
    if line.startswith("<circle") and attr(line, "r") == "6":
        return line.replace('repeatCount', 'begin="1.4s" repeatCount')
    if line.startswith("<polyline"):
        # fatigue curve draws once, then a marker pulses where it crosses the threshold
        return (draw(line, 1.0, 2.2) +
                f'<circle cx="536" cy="58" r="3.5" fill="{ACC}" opacity="0">'
                f'<animate attributeName="opacity" to="1" begin="3.1s" dur="0.3s" fill="freeze"/></circle>'
                f'<circle cx="536" cy="58" r="4" fill="none" stroke="{ACC}" opacity="0">'
                f'<animate attributeName="r" values="4;14" dur="1.8s" begin="3.2s" repeatCount="indefinite" {EASE}/>'
                f'<animate attributeName="opacity" values="0.9;0" dur="1.8s" begin="3.2s" repeatCount="indefinite"/></circle>')
    if line.startswith("<line") and "stroke-dasharray" in line:
        return draw(line.replace('stroke-dasharray="4 4" ', ""), 0.8, 0.8)
    if line.startswith("<text") and ">threshold<" in line:
        return fade(line.replace('x="536"', 'x="520"'), 0.9)  # leave room for the pulse marker
    if line.startswith("<text") and num(line, "y") == 50:
        return fade(line, 1.3, dy=4)
    return fade(line, 0.3)


def rag(i, line, ctx):
    x, y = num(line, "x"), num(line, "y")
    rnd = ctx.setdefault("rnd", random.Random(4))
    if line.startswith("<circle") and attr(line, "r") == "2.2":
        return pop_opacity(line, rnd.uniform(0.2, 1.0), 0.5)
    if line.startswith("<line") and attr(line, "x1") == "120":
        k = ctx["n"] = ctx.get("n", 0) + 1
        return draw(line, 1.2 + k * 0.08, 0.5)
    if line.startswith("<circle") and attr(line, "r") == "3":
        k = ctx["m"] = ctx.get("m", 0) + 1
        return line.replace('r="3"', 'r="0"').replace(
            "/>", f'><animate attributeName="r" to="3" begin="{1.5 + k*0.08:.2f}s" dur="0.35s" fill="freeze" {EASE}/></circle>')
    if line.startswith("<rect") and x == 115:
        return fade(line, 1.0)
    if line.startswith("<circle") and attr(line, "r") == "8":
        return line.replace('repeatCount', 'begin="1.1s" repeatCount')
    if line.startswith("<text") and y == 39:
        # query types itself into the box
        return (f'<clipPath id="qt"><rect x="34" y="28" width="0" height="16">'
                f'<animate attributeName="width" to="160" begin="0.3s" dur="0.9s" fill="freeze" calcMode="discrete" '
                f'keyTimes="{";".join(f"{k/21:.3f}" for k in range(22))}" '
                f'values="{";".join(str(round(k*160/21)) for k in range(22))}"/></rect></clipPath>'
                f'<g clip-path="url(#qt)">{line}</g>')
    if x is not None and x >= 250 and y is not None and 40 <= y <= 200:
        # result rows slide in from the right, one per row
        slot = min(int((y - 44) // 56), 2)
        if line.startswith("<rect") and attr(line, "height") == "4":
            return grow_width(line, 2.0 + slot * 0.2, 0.6)
        return slide(line, 1.6 + slot * 0.2, 24)
    if line.startswith("<text") and y in (222, 242):
        return fade(line, 2.5 + (y - 222) / 20 * 0.15, dy=4)
    return fade(line, 0.25)


HANDLERS = {"gemma": gemma, "karatpos": karatpos, "football": football, "rag": rag}


def animate(name):
    src = (SRC / f"{name}.svg").read_text().splitlines()
    out, ctx, inside = [], {}, False
    for i, line in enumerate(src):
        s = line.strip()
        if s.startswith('<g transform="translate(0,35)">'):
            inside = True
            out.append(line)
            continue
        if inside and s == "</g>":
            inside = False
            out.append(line)
            continue
        if inside and not s.startswith(("<pattern", '<rect x="1" y="0"')):
            s = HANDLERS[name](i, s, ctx)
        elif not inside and s.startswith("<text") and attr(s, "y") == "318":
            s = fade(s, 0.15, dy=6)
        out.append(s)
    svg = "\n".join(out).replace("#F1F5F9", ACC)
    svg = "".join(c if ord(c) < 128 else f"&#{ord(c)};" for c in svg)
    (OUT / f"{name}.svg").write_text(svg + "\n")


if __name__ == "__main__":
    for n in HANDLERS:
        animate(n)
    print("ok")
