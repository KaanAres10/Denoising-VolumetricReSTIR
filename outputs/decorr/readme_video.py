"""The README's videos (user-asked 2026-11-28) from run_readme_video.sh's frames: plain ReSTIR, five mutations and the
path-traced reference side by side, on the paper's display function (five_figures.display) and cropped to the whole
medium (five_figures.cover_view); each head names the denoiser and the paper's relative MSE for that setting (M cap 200,
five_denoisers/results.json).

    python readme_video.py <outputs/decorr> <label> <denoiser: rr|optix> [--width 1200] [--fps 12] [--out stem]

Writes <stem>.mp4 and <stem>.gif.
"""
import argparse
import json
import os
import sys

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import artifacts as art  # noqa: E402
import five_figures as ff  # noqa: E402
import make_video  # noqa: E402

FONTS = ("C:/Windows/Fonts/seguisb.ttf", "C:/Windows/Fonts/segoeui.ttf")
HEAD = 64  # pixels above each tile for its two-line head
GAP = 6
ORANGE = (235, 104, 52)  # five_figures.ORANGE: the zoom's box and frame, as on the cover
BOXES = {"bunnylanterns": (134, 738, 216, 1080)}  # (y, x, size) of the paper's box, at a frame this tall


def font(i, size):
    try:
        return ImageFont.truetype(FONTS[i], size)
    except OSError:
        return ImageFont.load_default()


def fit(img, shape):
    """`img` (h, w[, 3]) resized to `shape` (h, w), nearest for masks."""
    h, w = shape
    if img.shape[:2] == (h, w):
        return img
    if img.dtype == bool:
        return cv2.resize(img.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST).astype(bool)
    return cv2.resize(img.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA).astype(np.float64)


def heads(results, label, den):
    c = results[label]["histories"]["c200"]
    m0, m5 = c["m0"][den]["mean"], c["m5"][den]["mean"]
    change = ("%+.0f%%" % (100 * (m5 / m0 - 1))).replace("-", "\u2212")
    name = ff.NAMES[den]
    return [("Plain ReSTIR", "%s \u00b7 relMSE %.4f" % (name, m0)),
            ("+ 5 mutations", "%s \u00b7 relMSE %.4f (%s)" % (name, m5, change)),
            ("Reference", "path traced")]


def compose(tiles, titles, width, zooms=None, box=None):
    """One video frame `width` pixels wide on white: per column its head, the tile and, given `zooms`, the zoomed tile
    below it, framed in orange, with `box` (y, x, size as fractions of the tile) drawn on the tile -- the cover's
    layout."""
    n = len(tiles)
    side = (width - (n - 1) * GAP) // n
    rows = 1 if zooms is None else 2
    canvas = Image.new("RGB", (width, HEAD + rows * side + (rows - 1) * GAP), "white")
    draw = ImageDraw.Draw(canvas)
    bold, regular = font(0, 22), font(1, 16)
    line = max(2, side // 160)
    for i, (tile, (name, sub)) in enumerate(zip(tiles, titles)):
        x = i * (side + GAP)
        canvas.paste(Image.fromarray(tile).resize((side, side), Image.LANCZOS), (x, HEAD))
        if box is not None:
            by, bx, bs = box
            draw.rectangle([x + bx * side, HEAD + by * side, x + (bx + bs) * side, HEAD + (by + bs) * side],
                           outline=ORANGE, width=line)
        if zooms is not None:
            y0 = HEAD + side + GAP
            canvas.paste(Image.fromarray(zooms[i]).resize((side, side), Image.LANCZOS), (x, y0))
            draw.rectangle([x, y0, x + side - 1, y0 + side - 1], outline=ORANGE, width=line)
        for text, f, y, colour in ((name, bold, 8, (11, 11, 11)), (sub, regular, 38, (82, 81, 78))):
            w = draw.textlength(text, font=f)
            draw.text((x + (side - w) / 2, y), text, font=f, fill=colour)
    return canvas


def zoom_box(label, shape):
    """The zoom (y, x, size) in pixels of a frame of `shape`: the cover's for its setup, else the paper's box."""
    if label == ff.COVER[0]:
        return ff.COVER[2]
    y, x, s, h = BOXES[label]
    k = shape[0] / h
    return int(round(y * k)), int(round(x * k)), int(round(s * k))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("label")
    ap.add_argument("den", choices=("rr", "optix"))
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    with open(os.path.join(a.root, "five_denoisers", "results.json")) as fh:
        results = json.load(fh)
    plain = make_video.burst_frames(os.path.join(a.root, "video", a.label, a.den + "_m0"))
    mut = make_video.burst_frames(os.path.join(a.root, "video", a.label, a.den + "_m5"))
    n = min(len(plain), len(mut))
    if n == 0:
        raise SystemExit("no frames for %s %s" % (a.label, a.den))
    shape = plain[0].shape[:2]
    ref = fit(art.reference(a.root, a.label), shape)
    mask = fit(np.load(os.path.join(a.root, a.label, "noreuse", "c.medium.npy")), shape)
    show = ff.display(a.label, ref, mask)
    vy, vx, vs = ff.cover_view(mask)
    zy, zx, zs = zoom_box(a.label, shape)
    rgb = lambda img: (np.clip(show(img), 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8)  # noqa: E731
    crop = lambda img: rgb(img[vy:vy + vs, vx:vx + vs])  # noqa: E731
    zoom = lambda img: rgb(img[zy:zy + zs, zx:zx + zs])  # noqa: E731
    box = ((zy - vy) / vs, (zx - vx) / vs, zs / vs)
    titles = heads(results, a.label, a.den)
    ref_tile, ref_zoom = crop(ref), zoom(ref)
    frames = [compose([crop(plain[t]), crop(mut[t]), ref_tile], titles, a.width,
                      zooms=[zoom(plain[t]), zoom(mut[t]), ref_zoom], box=box) for t in range(n)]
    stem = a.out or os.path.join(a.root, "figs", "readme_%s_%s" % (a.label, a.den))
    W, H = frames[0].size
    vw = cv2.VideoWriter(stem + ".mp4", cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (W - W % 2, H - H % 2))
    for f in frames:
        vw.write(cv2.cvtColor(np.asarray(f), cv2.COLOR_RGB2BGR)[:H - H % 2, :W - W % 2])
    vw.release()
    pal = frames[0].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    gif = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    gif[0].save(stem + ".gif", save_all=True, append_images=gif[1:], duration=int(1000 / a.fps), loop=0, optimize=True)
    print(stem, "%d frames, %dx%d" % (n, W, H))


if __name__ == "__main__":
    main()
