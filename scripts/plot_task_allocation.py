"""Reproduce Figure 1 from the distribution of task productivities in (A3).

The relative price and the elasticity across tasks are illustrative.
Times New Roman matches the article. STIX ships with Matplotlib.
"""

from math import log
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

OUTPUT = Path(__file__).resolve().parents[1] / "figures_rewrite" / "task_allocation.pdf"
tau, xi, wL, wX = 0.5, 0.1, 0.9, 0.1
price = 0.01
power = 8


def cdf(b, s):
    """Fraction with productivity at most b from (A3), including the atom at zero."""
    r = (s - 1) / s
    z0 = (wL + wX * xi**r) ** (1 / r)
    if b <= 0:
        return (z0 / (wL ** (1 / r))) ** (1 - tau) if s < 1 else 0.0
    if b >= ceiling(s):
        return 1.0
    x = ((1 / b - xi) * wX / wL) ** s - xi
    z = (wL + wX * (x + xi) ** r) ** (1 / r)
    return (z0 / z) ** (1 - tau) / (1 + b * x) ** tau


def ceiling(s):
    return 1 / (xi + wL / wX * xi ** (1 / s))


def alternate(b, s):
    if b == 0:
        return cdf(0, s)
    r = (s - 1) / s
    z0 = (wL + wX * xi**r) ** (1 / r)
    c = ((1 - b * xi) ** (1 - s) * wL**s + b ** (1 - s) * wX**s) ** (1 / (1 - s))
    x = ((1 / b - xi) * wX / wL) ** s - xi
    return (z0 * c) ** (1 - tau) / (1 + b * x)


def points(s):
    # Parameterize the inverse CDF as (F(b),b), evaluated at equally spaced display heights.
    cap = ceiling(s)
    samples = [cap * (k / 1200) ** power for k in range(0, 1201)]
    samples.append(price)
    return [(cdf(b, s), b) for b in sorted(samples)]


def inspect(s):
    xy = points(s)
    for (f, b), (g, c) in zip(xy, xy[1:]):
        assert 0 <= f <= g <= 1
        assert abs(alternate(b, s) - f) < 1e-12
    assert xy[-1] == (1.0, ceiling(s))
    vs = [i for i, b in xy if b == price]
    assert len(vs) == 1 and 0 <= cdf(0, s) < vs[0] < 1
    return dict(
        sigma_infinity=s,
        p0=ceiling(s),
        human_only=cdf(0, s),
        workers=cdf(price, s),
        AI=1 - cdf(price, s),
    )


def register_fonts():
    from os import environ

    win = Path(environ.get("WINDIR", "C:/Windows")) / "Fonts"
    if (win / "times.ttf").is_file():
        files = [win / (name + ".ttf") for name in ("times", "timesi", "timesbd")]
    else:
        from matplotlib import get_data_path

        folder = Path(get_data_path()) / "fonts" / "ttf"
        files = [
            folder / (name + ".ttf")
            for name in ("STIXGeneral", "STIXGeneralItalic", "STIXGeneralBol")
        ]
    for key, file in zip(("rm", "it", "bf"), files):
        fm.registerFont(TTFont(key, str(file)))


def plot(output=OUTPUT):
    data = [inspect(s) for s in (0.90, 1.50)]
    register_fonts()
    W, H = 484, 234
    c = Canvas(str(output), pagesize=(W, H), pageCompression=1, invariant=True)
    c.setTitle("AI productivity and task allocation")
    c.setSubject(
        "Illustration of Proposition 1 using the task distribution in Appendix A"
    )
    c.setAuthor("Oliver Pardo")
    ink = "#18283A"
    axis = "#44515B"
    fg = "#192431"
    paper = "#FFFFFF"
    graph = "#152F43"
    grey = "#CBD5D9"
    worker = "#145A78"
    auto = "#8E420D"
    sky = "#E2EFF5"
    sand = "#FBE8D3"
    dull = "#4D5D68"

    def path(points, color=ink, width=0.7, dash=(), cap=0):
        c.saveState()
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(width)
        c.setDash(list(dash))
        c.setLineJoin(1)
        c.setLineCap(cap)
        p = c.beginPath()
        p.moveTo(*points[0])
        for a in points[1:]:
            p.lineTo(*a)
        c.drawPath(p, stroke=1, fill=0)
        c.restoreState()

    def rect(x, y, w, h, clr):
        c.setFillColor(HexColor(clr))
        c.rect(x, y, w, h, fill=1, stroke=0)

    def mark(x, y, r, fill=ink, edge=paper, stroke=0.7):
        c.setFillColor(HexColor(fill))
        c.setStrokeColor(HexColor(edge))
        c.setLineWidth(stroke)
        c.circle(x, y, r, fill=1, stroke=1)

    def typeset(x, y, bits, size=10, col=fg, align="center"):
        parts = []
        if isinstance(bits, str):
            bits = [("rm", bits)]
        for tag, text in bits:
            face = {"low": "rm", "li": "it", "high": "rm"}.get(tag, tag)
            dy = size * (-0.22 if tag in ("low", "li") else 0.4 if tag == "high" else 0)
            pt = size * (0.73 if tag in ("low", "li", "high") else 1)
            parts.append((face, text, pt, dy, fm.stringWidth(text, face, pt)))
        x -= sum(k[4] for k in parts) * {"left": 0, "center": 0.5, "right": 1}[align]
        c.setFillColor(HexColor(col))
        for face, text, pt, dy, dx in parts:
            c.setFont(face, pt)
            c.drawString(x, y + dy, text)
            x += dx

    def label(x, y, v):
        if 0 < v < 0.001:
            typeset(
                x,
                y,
                [("rm", "10"), ("high", "−" + str(round(-log(v) / log(10))))],
                9.6,
                axis,
                "right",
            )
        else:
            typeset(x, y, f"{v:g}", 9.5, axis, "right")

    lmargin = 49
    rmargin = 11
    gap = 19
    w = (W - lmargin - rmargin - gap) / 2
    lo, hi = 40, 206

    def Y(b):
        return lo + (hi - lo) * (b ** (1 / power)) / 1.155

    bi = [("it", "b"), ("li", "i")]
    for j, v in enumerate(data):
        s = v["sigma_infinity"]
        x0 = lmargin + j * (w + gap)
        x1 = x0 + w
        xc = lambda f: x0 + w * f
        cut = xc(v["workers"])
        ycut = Y(price)
        rect(x0, lo, cut - x0, hi - lo, sky)
        rect(cut, lo, x1 - cut, hi - lo, sand)
        typeset(
            x0 + w / 2,
            hi + 10,
            [
                ("bf", "Panel " + ("A" if j == 0 else "B") + ".   "),
                ("it", "σ"),
                ("low", "∞"),
                ("rm", f" = {s:.2f}"),
            ],
            11.5,
        )
        for tk in (0, 1e-6, 0.001, 0.01, 0.1, 1):
            y = Y(tk)
            if tk not in (price, 0, 1):
                path([(x0, y), (x1, y)], grey, 0.42)
            if j == 0:
                label(x0 - 5.2, y - 3.1, tk)
                path([(x0 - 2.4, y), (x0, y)], axis, 0.6)
        for tick in [0, 25, 50, 75, 100]:
            x = xc(tick / 100)
            path([(x, lo - 3), (x, lo)], axis, 0.6)
            typeset(x, lo - 13.6, str(tick), 9.5, axis)
        path([(x0, hi), (x0, lo), (x1, lo)], axis, 0.7)
        path([(cut, lo), (cut, ycut)], "#5F6B72", 0.7, (2, 2))
        path([(x0, ycut), (x1, ycut)], "#404C58", 1, (5, 3))
        typeset(x0 + 7, ycut + 4.2, [("it", "p"), ("rm", " = 0.01")], 10, fg, "left")
        coords = [(xc(q), Y(b)) for q, b in points(s)]
        if j == 0:
            path([(x0, lo), coords[0]], graph, 2.1)
            mark(coords[0][0], lo, 1.95, graph, graph, 0.15)
            typeset(
                xc(v["human_only"] / 2), lo + 6.2, bi + [("rm", " = 0")], 9.9, graph
            )
        path(coords, graph, 1.88)
        if j == 1:
            mark(x0, lo, 2.2, paper, graph, 0.9)
        mark(cut, ycut, 2.85, graph, paper, 0.8)
        end = Y(v["p0"])
        mark(x1, end, 2.65, graph, paper, 0.55)
        typeset(
            x1 - 5,
            end + 4.5,
            [("it", "p"), ("low", "0"), ("rm", f" ≈ {v['p0']:.3f}")],
            10,
            graph,
            "right",
        )
        typeset((x0 + cut) / 2, lo + 46.0, [("bf", "Workers")], 10.7, worker)
        typeset((cut + x1) / 2, lo + 46.0, [("bf", "AI")], 10.7, auto)
        typeset((x0 + cut) / 2, lo + 33.4, f"{100 * v['workers']:.1f}%", 10.4, worker)
        typeset((cut + x1) / 2, lo + 33.4, f"{100 * v['AI']:.1f}%", 10.4, auto)
    typeset(
        (lmargin + W - rmargin) / 2,
        6.8,
        "Task percentile, from lowest to highest AI productivity",
        11.3,
        fg,
    )
    c.saveState()
    c.translate(10.3, (lo + hi) / 2)
    c.rotate(90)
    typeset(0, 0, [("rm", "AI productivity, ")] + bi, 11.4, fg)
    c.restoreState()
    c.showPage()
    c.save()


if __name__ == "__main__":
    plot()
