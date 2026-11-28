"""web_figures.py's pure helpers: the error colouring matches the paper's scale and the outside colour.

    python -m unittest test_web_figures -v
"""
import unittest

import numpy as np

import five_figures as ff
import web_figures as wf


class TestErrorRgb(unittest.TestCase):
    def test_outside_is_the_papers_grey(self):
        rgb = wf.error_rgb(np.array([[np.nan]]), 1.0)
        self.assertEqual(tuple(rgb[0, 0]), tuple(int(ff.OUTSIDE[i:i + 2], 16) for i in (1, 3, 5)))

    def test_too_bright_is_red_too_dark_is_blue(self):
        rgb = wf.error_rgb(np.array([[1.0, -1.0]]), 1.0).astype(int)
        self.assertGreater(rgb[0, 0, 0], rgb[0, 0, 2])  # +lim: red
        self.assertGreater(rgb[0, 1, 2], rgb[0, 1, 0])  # -lim: blue

    def test_beyond_the_limit_clips(self):
        a = wf.error_rgb(np.array([[5.0, 1.0]]), 1.0)
        self.assertEqual(tuple(a[0, 0]), tuple(a[0, 1]))

    def test_zero_is_near_white(self):
        self.assertGreater(wf.error_rgb(np.array([[0.0]]), 1.0).min(), 230)


class TestChange(unittest.TestCase):
    def test_percent_change(self):
        self.assertEqual(wf.change(0.05, 0.01), -80)


if __name__ == "__main__":
    unittest.main()
