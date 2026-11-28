"""readme_video.py's pure helpers: heads from the results, frame composition and resizing.

    python -m unittest test_readme_video -v
"""
import unittest

import numpy as np

import readme_video as rv


class TestHeads(unittest.TestCase):
    def test_names_the_denoiser_and_the_change(self):
        results = {"s": {"histories": {"c200": {"m0": {"rr": {"mean": 0.2}}, "m5": {"rr": {"mean": 0.1}}}}}}
        h = rv.heads(results, "s", "rr")
        self.assertEqual(h[0], ("Plain ReSTIR", "DLSS RR · relMSE 0.2000"))
        self.assertEqual(h[1], ("+ 5 mutations", "DLSS RR · relMSE 0.1000 (−50%)"))
        self.assertEqual(h[2][0], "Reference")


class TestCompose(unittest.TestCase):
    def test_three_square_tiles_fill_the_width(self):
        tile = np.zeros((10, 10, 3), np.uint8)
        frame = rv.compose([tile] * 3, [("a", "b")] * 3, 312)
        side = (312 - 2 * rv.GAP) // 3
        self.assertEqual(frame.size, (312, rv.HEAD + side))
        self.assertEqual(frame.getpixel((side // 2, rv.HEAD + side // 2)), (0, 0, 0))  # a tile
        self.assertEqual(frame.getpixel((side + rv.GAP // 2, rv.HEAD + side // 2)), (255, 255, 255))  # the gap


class TestCoverLayout(unittest.TestCase):
    def test_zoom_row_under_the_tiles_framed_in_orange(self):
        tile = np.zeros((10, 10, 3), np.uint8)
        frame = rv.compose([tile] * 3, [("a", "b")] * 3, 312, zooms=[tile] * 3, box=(0.25, 0.25, 0.5))
        side = (312 - 2 * rv.GAP) // 3
        self.assertEqual(frame.size, (312, rv.HEAD + 2 * side + rv.GAP))
        self.assertEqual(frame.getpixel((0, rv.HEAD + side + rv.GAP)), rv.ORANGE)  # the zoom's frame
        self.assertEqual(frame.getpixel((side // 4, rv.HEAD + side // 2)), rv.ORANGE)  # the box's left edge

    def test_the_covers_zoom_for_the_swarm(self):
        import five_figures as ff
        self.assertEqual(rv.zoom_box("bunnyswarm_d3", (540, 960)), ff.COVER[2])

    def test_the_papers_box_scaled_to_the_frame(self):
        self.assertEqual(rv.zoom_box("bunnylanterns", (720, 1280)), (89, 492, 144))


class TestOrbit(unittest.TestCase):
    def test_wide_tiles_keep_their_aspect(self):
        tile = np.zeros((9, 16, 3), np.uint8)
        frame = rv.compose_wide([tile] * 2, [("a", "b")] * 2, 326)
        tw = (326 - rv.GAP) // 2
        self.assertEqual(frame.size, (326, rv.HEAD + round(tw * 9 / 16)))

    def test_orbit_heads_carry_no_relmse(self):
        h = rv.orbit_heads("rr")
        self.assertEqual([x[0] for x in h], ["Plain ReSTIR", "+ 5 mutations"])
        self.assertTrue(all("relMSE" not in x[1] and "M cap 200" in x[1] for x in h))

    def test_orbit_heads_add_the_reference(self):
        self.assertEqual(rv.orbit_heads("optix", reference=True)[2], ("Reference", "path traced"))

    def test_orbit_reference_in_pose_order_and_resized(self):
        import json
        import os
        import tempfile
        import cv2
        with tempfile.TemporaryDirectory() as d:
            for f, v in ((256, 2.0), (128, 1.0)):
                cv2.imwrite(os.path.join(d, "r.Accum.output.%d.exr" % f), np.full((2, 4, 3), v, np.float32))
            with open(os.path.join(d, "r.poses.json"), "w") as fh:
                json.dump({"frames": {"256": 1, "128": 0}}, fh)
            got = rv.orbit_reference(d, (4, 8))
        self.assertEqual([g.shape for g in got], [(4, 8, 3)] * 2)
        self.assertEqual([float(g[0, 0, 0]) for g in got], [1.0, 2.0])

    def test_no_reference_run_gives_none(self):
        self.assertEqual(rv.orbit_reference("does-not-exist", (4, 8)), [])

    def test_orbit_frames_in_frame_order(self):
        import os
        import tempfile
        import cv2
        with tempfile.TemporaryDirectory() as d:
            for f in (1000, 801, 900):
                cv2.imwrite(os.path.join(d, "o.Denoiser.output.%d.exr" % f), np.full((2, 2, 3), f, np.float32))
            got = [int(x[0, 0, 0]) for x in rv.orbit_frames(d)]
        self.assertEqual(got, [801, 900, 1000])


class TestContentBox(unittest.TestCase):
    def test_union_of_the_lit_pixels_padded(self):
        a = np.zeros((100, 200, 3), np.uint8)
        b = a.copy()
        a[40:50, 60:70] = 255
        b[45:60, 90:100] = 255
        self.assertEqual(rv.content_box([a, b], pad=0.0), (40, 60, 60, 100))
        self.assertEqual(rv.content_box([a, b], pad=0.1), (30, 70, 40, 120))


class TestFit(unittest.TestCase):
    def test_masks_stay_boolean(self):
        m = np.zeros((4, 4), bool)
        m[:2] = True
        out = rv.fit(m, (2, 2))
        self.assertEqual(out.dtype, bool)
        self.assertTrue(out[0].all() and not out[1].any())

    def test_same_shape_is_untouched(self):
        img = np.ones((3, 3, 3))
        self.assertIs(rv.fit(img, (3, 3)), img)


if __name__ == "__main__":
    unittest.main()
