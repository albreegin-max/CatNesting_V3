import math
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from catnesting.core.assemble import build_parts  # noqa: E402
from catnesting.core.project import Project, SheetSettings  # noqa: E402
from catnesting.export.writers import write_dxf, write_svg  # noqa: E402
from catnesting.importer import read_drawing  # noqa: E402
from catnesting.nesting.engine import nest  # noqa: E402


def make_result(files, rotation=3, qty=2, texture=False):
    pr = Project()
    for f in files:
        pr.add_raw(read_drawing(os.path.join(ROOT, "samples", f)))
    gs = [g for _, g in pr.entries()]
    for g in gs:
        g.qty, g.rotation = qty, rotation
    s = SheetSettings(width=2000, height=1200, margin=10, gap=6, variants=1, keep_texture=texture)
    return nest(gs, s)[0], gs


class TestExport(unittest.TestCase):
    def roundtrip(self, res, writer, ext):
        sheet = res.sheets[0]
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "out." + ext)
            writer(p, sheet, include_outline=False)
            text = open(p, encoding="utf-8").read()
            back = build_parts(read_drawing(p))
        return sheet, text, back

    def check_same(self, sheet, back, tol=0.004, dy=0.0):
        self.assertEqual(len(back.parts), len(sheet.placed))
        want = sorted(p.part.area for p in sheet.placed)
        got = sorted(p.area for p in back.parts)
        for a, b in zip(want, got):
            self.assertAlmostEqual(a, b, delta=a * tol)
        # координаты: общий габарит совпадает с расчётным положением деталей
        bx0 = min(p.bbox[0] for p in sheet.placed)
        by0 = min(p.bbox[1] for p in sheet.placed)
        bx1 = max(p.bbox[2] for p in sheet.placed)
        by1 = max(p.bbox[3] for p in sheet.placed)
        gx0 = min(p.bbox[0] for p in back.parts)
        gy0 = min(p.bbox[1] for p in back.parts)
        gx1 = max(p.bbox[2] for p in back.parts)
        gy1 = max(p.bbox[3] for p in back.parts)
        for a, b in ((bx0, gx0), (by0 + dy, gy0), (bx1, gx1), (by1 + dy, gy1)):
            self.assertAlmostEqual(a, b, delta=0.1)

    def test_dxf_roundtrip_curves_rotated(self):
        res, _ = make_result(["02_u_and_c_shapes.dxf", "03_plate_with_holes_spline_ellipse.dxf"])
        sheet, text, back = self.roundtrip(res, write_dxf, "dxf")
        self.check_same(sheet, back)
        kinds = set(re.findall(r"\n0\r?\n([A-Z]+)\r?\n5\r?\n", text))
        for k in ("LWPOLYLINE", "ELLIPSE", "SPLINE", "CIRCLE"):
            self.assertIn(k, kinds)

    def test_svg_roundtrip_curves_rotated(self):
        res, _ = make_result(["02_u_and_c_shapes.dxf", "03_plate_with_holes_spline_ellipse.dxf"])
        sheet, text, back = self.roundtrip(res, write_svg, "svg")
        # читатель SVG переворачивает Y без сдвига: возвращённые координаты ниже на высоту листа
        self.check_same(sheet, back, dy=-sheet.height)
        self.assertIn("A", text)
        self.assertIn("C", text)

    def test_svg_source_to_both(self):
        res, _ = make_result(["05_shapes.svg"])
        for writer, ext in ((write_dxf, "dxf"), (write_svg, "svg")):
            sheet, _, back = self.roundtrip(res, writer, ext)
            self.check_same(sheet, back, dy=-sheet.height if ext == "svg" else 0.0)

    def test_units_scale_one_to_one(self):
        res, _ = make_result(["01_rectangles.dxf"], rotation=0, qty=1, texture=True)
        sheet = res.sheets[0]
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "a.svg")
            write_svg(p, sheet)
            t = open(p, encoding="utf-8").read()
        self.assertIn('width="2000mm"', t)
        self.assertIn('viewBox="0 0 2000 1200"', t)


if __name__ == "__main__":
    unittest.main()
