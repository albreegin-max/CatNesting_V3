"""Экспорт готовой раскладки в DXF и SVG. Масштаб 1:1, миллиметры.

Дуги, окружности, эллипсы и кривые остаются кривыми:
  DXF: окружность -> CIRCLE; контур из линий и дуг -> один замкнутый LWPOLYLINE с bulge;
       эллипс -> ELLIPSE; сплайн и кривая Безье -> SPLINE.
  SVG: дуги -> команды A, кривые Безье -> C, сплайны -> цепочка кубических кривых (погрешность 0,005 мм).
Слои / группы: SHEET (контур листа), CUT_OUTER (внешние контуры), CUT_INNER (отверстия и вырезы).
"""
from __future__ import annotations

import math

import numpy as np

from ..core.geometry import TWO_PI, CubicSeg, EllipseSeg, LineSeg, SplineSeg

LAYERS = {"0": 7, "SHEET": 5, "CUT_INNER": 1, "CUT_OUTER": 7}


# ------------------------------------------------------------------ общее
def sheet_loops(sheet):
    """[(слой, [сегменты в координатах листа])] для всех контуров всех деталей листа."""
    out = []
    for p in sheet.placed:
        out.append(("CUT_OUTER", [s.transformed(p.matrix) for s in p.part.outer.segments]))
        for h in p.part.holes:
            out.append(("CUT_INNER", [s.transformed(p.matrix) for s in h.segments]))
    return out


def _det(s: EllipseSeg) -> float:
    return float(s.u[0] * s.v[1] - s.u[1] * s.v[0])


def _circle_radius(s: EllipseSeg):
    ru, rv = float(np.hypot(*s.u)), float(np.hypot(*s.v))
    if abs(ru - rv) <= 1e-6 * max(ru, 1.0) and abs(float(s.u @ s.v)) <= 1e-6 * ru * rv:
        return ru
    return None


def _signed_sweep(s: EllipseSeg) -> float:
    """Угол обхода дуги в координатах чертежа (>0 — против часовой стрелки)."""
    return (s.t1 - s.t0) * (1.0 if _det(s) >= 0 else -1.0)


def _is_full(s: EllipseSeg) -> bool:
    return abs(abs(s.t1 - s.t0) - TWO_PI) < 1e-9


def _ccw_range(ts: float, tm: float, te: float):
    if (tm - ts) % TWO_PI <= (te - ts) % TWO_PI:
        return ts % TWO_PI, te % TWO_PI
    return te % TWO_PI, ts % TWO_PI


def _major_frame(s: EllipseSeg):
    """Большая ось, отношение осей и единичные векторы для DXF ELLIPSE."""
    M = np.array([[s.u[0], s.v[0]], [s.u[1], s.v[1]]])
    U, S, _ = np.linalg.svd(M)
    a = U[:, 0] * S[0]
    ah = U[:, 0]
    nh = np.array([-ah[1], ah[0]])
    return a, float(S[1] / S[0]), ah, nh, float(S[0]), float(S[1])


def spline_to_cubics(s: SplineSeg, tol: float = 0.005) -> list[CubicSeg]:
    u0, u1 = s.domain
    n = max(4, len(s.ctrl))
    while True:
        us = np.linspace(u0, u1, n + 1)
        h = (u1 - u0) * 1e-6
        P = [s.point(u) for u in us]
        D = []
        for u in us:
            a, b = max(u - h, u0), min(u + h, u1)
            D.append((s.point(b) - s.point(a)) / (b - a))
        cubics, err = [], 0.0
        for i in range(n):
            dt = us[i + 1] - us[i]
            c = CubicSeg(P[i], P[i] + D[i] * dt / 3.0, P[i + 1] - D[i + 1] * dt / 3.0, P[i + 1])
            for f in (0.25, 0.5, 0.75):
                err = max(err, float(np.hypot(*(c.point(f)[0] - s.point(us[i] + f * dt)))))
            cubics.append(c)
        if err <= tol or n >= 512:
            return cubics
        n *= 2


# ------------------------------------------------------------------- DXF
class _Dxf:
    def __init__(self):
        self.lines: list[str] = []
        self.h = 0x30

    def g(self, code, value):
        if isinstance(value, float):
            value = f"{value:.6f}"
        self.lines.append(f"{code}\n{value}")

    def handle(self) -> str:
        self.h += 1
        return f"{self.h:X}"

    def start(self, etype: str, layer: str, sub: str):
        self.g(0, etype)
        self.g(5, self.handle())
        self.g(100, "AcDbEntity")
        self.g(8, layer)
        self.g(100, sub)

    # ---- сущности
    def line(self, layer, a, b):
        self.start("LINE", layer, "AcDbLine")
        for c, v in ((10, a[0]), (20, a[1]), (30, 0.0), (11, b[0]), (21, b[1]), (31, 0.0)):
            self.g(c, float(v))

    def circle(self, layer, c, r):
        self.start("CIRCLE", layer, "AcDbCircle")
        for code, v in ((10, c[0]), (20, c[1]), (30, 0.0), (40, r)):
            self.g(code, float(v))

    def arc(self, layer, c, r, a0, a1):
        self.start("ARC", layer, "AcDbCircle")
        for code, v in ((10, c[0]), (20, c[1]), (30, 0.0), (40, r)):
            self.g(code, float(v))
        self.g(100, "AcDbArc")
        self.g(50, float(math.degrees(a0) % 360.0))
        self.g(51, float(math.degrees(a1) % 360.0))

    def ellipse(self, layer, c, major, ratio, t0, t1):
        self.start("ELLIPSE", layer, "AcDbEllipse")
        for code, v in ((10, c[0]), (20, c[1]), (30, 0.0), (11, major[0]), (21, major[1]), (31, 0.0),
                        (210, 0.0), (220, 0.0), (230, 1.0), (40, ratio), (41, t0), (42, t1)):
            self.g(code, float(v))

    def spline(self, layer, degree, ctrl, knots, weights=None):
        self.start("SPLINE", layer, "AcDbSpline")
        for code, v in ((210, 0.0), (220, 0.0), (230, 1.0)):
            self.g(code, v)
        self.g(70, 8 | (4 if weights is not None else 0))
        self.g(71, int(degree))
        self.g(72, len(knots))
        self.g(73, len(ctrl))
        self.g(74, 0)
        for k in knots:
            self.g(40, float(k))
        if weights is not None:
            for w in weights:
                self.g(41, float(w))
        for p in ctrl:
            self.g(10, float(p[0]))
            self.g(20, float(p[1]))
            self.g(30, 0.0)

    def lwpolyline(self, layer, verts, bulges, closed=True):
        self.start("LWPOLYLINE", layer, "AcDbPolyline")
        self.g(90, len(verts))
        self.g(70, 1 if closed else 0)
        for p, b in zip(verts, bulges):
            self.g(10, float(p[0]))
            self.g(20, float(p[1]))
            if abs(b) > 1e-12:
                self.g(42, float(b))

    # ---- сегмент -> сущности
    def segment(self, layer, s):
        if isinstance(s, LineSeg):
            self.line(layer, s.p0, s.p1)
        elif isinstance(s, EllipseSeg):
            self._ellipse_seg(layer, s)
        elif isinstance(s, CubicSeg):
            self.spline(layer, 3, [s.p0, s.p1, s.p2, s.p3], [0, 0, 0, 0, 1, 1, 1, 1])
        elif isinstance(s, SplineSeg):
            self.spline(layer, s.degree, s.ctrl, s.knots, s.weights)

    def _ellipse_seg(self, layer, s: EllipseSeg):
        r = _circle_radius(s)
        p0, p1 = s.start(), s.end()
        pm = s.point(0.5 * (s.t0 + s.t1))[0]
        if r is not None:
            if _is_full(s):
                self.circle(layer, s.c, r)
                return
            a0, am, a1 = (math.atan2(*(p - s.c)[::-1]) for p in (p0, pm, p1))
            ts, te = _ccw_range(a0, am, a1)
            self.arc(layer, s.c, r, ts, te)
            return
        a, ratio, ah, nh, s0, s1 = _major_frame(s)
        if _is_full(s):
            self.ellipse(layer, s.c, a, ratio, 0.0, TWO_PI)
            return

        def par(p):
            q = p - s.c
            return math.atan2(float(q @ nh) / s1, float(q @ ah) / s0)

        ts, te = _ccw_range(par(p0), par(pm), par(p1))
        self.ellipse(layer, s.c, a, ratio, ts, te)

    # ---- контур
    def loop(self, layer, segs):
        if len(segs) == 1 and isinstance(segs[0], EllipseSeg) and _is_full(segs[0]):
            self._ellipse_seg(layer, segs[0])
            return
        simple = all(isinstance(s, LineSeg) or (isinstance(s, EllipseSeg) and _circle_radius(s) is not None
                                                and not _is_full(s)) for s in segs)
        if simple:
            verts = [s.start() for s in segs]
            bulges = [math.tan(_signed_sweep(s) / 4.0) if isinstance(s, EllipseSeg) else 0.0 for s in segs]
            self.lwpolyline(layer, verts, bulges, True)
        else:
            for s in segs:
                self.segment(layer, s)

    def text(self) -> str:
        g = _Dxf()
        g.h = 0x10
        head = ["0\nSECTION\n2\nHEADER", "9\n$ACADVER\n1\nAC1015", "9\n$INSUNITS\n70\n4",
                "9\n$MEASUREMENT\n70\n1", "9\n$HANDSEED\n5\nFFFFF", "0\nENDSEC",
                "0\nSECTION\n2\nTABLES",
                f"0\nTABLE\n2\nLTYPE\n5\n{g.handle()}\n100\nAcDbSymbolTable\n70\n1",
                f"0\nLTYPE\n5\n{g.handle()}\n100\nAcDbSymbolTableRecord\n100\nAcDbLinetypeTableRecord\n"
                "2\nCONTINUOUS\n70\n0\n3\nSolid line\n72\n65\n73\n0\n40\n0.0",
                "0\nENDTAB",
                f"0\nTABLE\n2\nLAYER\n5\n{g.handle()}\n100\nAcDbSymbolTable\n70\n{len(LAYERS)}"]
        for name, color in LAYERS.items():
            head.append(f"0\nLAYER\n5\n{g.handle()}\n100\nAcDbSymbolTableRecord\n100\nAcDbLayerTableRecord\n"
                        f"2\n{name}\n70\n0\n62\n{color}\n6\nCONTINUOUS")
        head += ["0\nENDTAB", "0\nENDSEC", "0\nSECTION\n2\nENTITIES"]
        return "\n".join(head + self.lines + ["0\nENDSEC", "0\nEOF"]) + "\n"


def write_dxf(path: str, sheet, include_outline: bool = True):
    d = _Dxf()
    if include_outline:
        W, H = sheet.width, sheet.height
        d.lwpolyline("SHEET", [(0, 0), (W, 0), (W, H), (0, H)], [0, 0, 0, 0], True)
    for layer, segs in sheet_loops(sheet):
        d.loop(layer, segs)
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(d.text())


# ------------------------------------------------------------------- SVG
def _f(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _svg_loop(segs) -> str:
    out = [f"M{_f(segs[0].start()[0])} {_f(segs[0].start()[1])}"]

    def arc(s: EllipseSeg, ta, tb):
        _, _, _, _, s0, s1 = _major_frame(s)
        U, _, _ = np.linalg.svd(np.array([[s.u[0], s.v[0]], [s.u[1], s.v[1]]]))
        rot = math.degrees(math.atan2(U[1, 0], U[0, 0]))
        p = s.point(tb)[0]
        large = 1 if abs(tb - ta) > math.pi + 1e-12 else 0
        sweep = 1 if (_det(s) > 0) == (tb > ta) else 0
        return f"A{_f(s0)} {_f(s1)} {_f(rot)} {large} {sweep} {_f(p[0])} {_f(p[1])}"

    for s in segs:
        if isinstance(s, LineSeg):
            out.append(f"L{_f(s.p1[0])} {_f(s.p1[1])}")
        elif isinstance(s, EllipseSeg):
            if _is_full(s):
                mid = s.t0 + (s.t1 - s.t0) / 2.0
                out += [arc(s, s.t0, mid), arc(s, mid, s.t1)]
            else:
                out.append(arc(s, s.t0, s.t1))
        elif isinstance(s, CubicSeg):
            out.append(f"C{_f(s.p1[0])} {_f(s.p1[1])} {_f(s.p2[0])} {_f(s.p2[1])} {_f(s.p3[0])} {_f(s.p3[1])}")
        elif isinstance(s, SplineSeg):
            for c in spline_to_cubics(s):
                out.append(f"C{_f(c.p1[0])} {_f(c.p1[1])} {_f(c.p2[0])} {_f(c.p2[1])} {_f(c.p3[0])} {_f(c.p3[1])}")
    out.append("Z")
    return "".join(out)


def write_svg(path: str, sheet, include_outline: bool = True):
    W, H = sheet.width, sheet.height
    flip = np.array([[1.0, 0.0, 0.0], [0.0, -1.0, H], [0.0, 0.0, 1.0]])   # CAD (Y вверх) -> SVG (Y вниз)
    groups = {"CUT_OUTER": [], "CUT_INNER": []}
    for layer, segs in sheet_loops(sheet):
        groups[layer].append(_svg_loop([s.transformed(flip) for s in segs]))
    rows = ['<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{_f(W)}mm" height="{_f(H)}mm" '
            f'viewBox="0 0 {_f(W)} {_f(H)}">']
    if include_outline:
        rows.append(f'  <g id="SHEET" fill="none" stroke="#0000ff" stroke-width="0.2">'
                    f'<path d="M0 0H{_f(W)}V{_f(H)}H0Z"/></g>')
    for name, color in (("CUT_INNER", "#ff0000"), ("CUT_OUTER", "#000000")):
        rows.append(f'  <g id="{name}" fill="none" stroke="{color}" stroke-width="0.2">')
        rows += [f'    <path d="{d}"/>' for d in groups[name]]
        rows.append("  </g>")
    rows.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")
