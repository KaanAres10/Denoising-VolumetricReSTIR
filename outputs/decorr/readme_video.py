"""The README's videos (user-asked 2026-11-28) from run_readme_video.sh's frames: plain ReSTIR, five mutations and the
path-traced reference side by side, on the paper's display function (five_figures.display) and cropped to the whole
medium (five_figures.cover_view); each head names the denoiser and the paper's relative MSE for that setting (M cap 200,
five_denoisers/results.json).

    python readme_video.py <outputs/decorr> <label> <denoiser: rr|optix> [--width 1200] [--fps 12] [--out stem]

    python readme_video.py <outputs/decorr> <label> <denoiser> --orbit [--width 1200]

--orbit: run_readme_orbit.sh's moving-camera frames instead, plain ReSTIR and five mutations side by side over the
whole frame (no reference or zoom: the view moves; no relMSE: the paper measured static views).

Writes <stem>.mp4 and <stem>.gif.
"""
import glob
import re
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


def orbit_frames(d):
    """A run_readme_orbit.sh run's captured denoiser frames, in frame order (BGR floats)."""
    paths = glob.glob(os.path.join(d, "*.output.*.exr"))
    paths.sort(key=lambda p: int(re.search(r"\.(\d+)\.exr$", p).group(1)))
    import m_corr as mc
    return [np.nan_to_num(mc.read_exr(p)[..., :3][..., ::-1].astype(np.float64), posinf=0.0) for p in paths]


def orbit_heads(den, reference=False):
    name = ff.NAMES[den]
    heads = [("Plain ReSTIR", "%s · M cap 200" % name), ("+ 5 mutations", "%s · M cap 200" % name)]
    return heads + [("Reference", "path traced")] if reference else heads


def orbit_reference(d, shape):
    """orbit_reference.py's frames in pose order, resized to `shape` (h, w) (BGR floats), or [] without a run."""
    poses_file = os.path.join(d, "r.poses.json")
    if not os.path.exists(poses_file):
        return []
    with open(poses_file) as fh:
        frames = json.load(fh)["frames"]
    import m_corr as mc
    out = []
    for f, _pose in sorted(frames.items(), key=lambda kv: kv[1]):
        p = os.path.join(d, "r.Accum.output.%s.exr" % f)
        if not os.path.exists(p):
            return out
        img = np.nan_to_num(mc.read_exr(p)[..., :3][..., ::-1].astype(np.float64), posinf=0.0)
        out.append(fit(img, shape))
    return out


def compose_wide(tiles, titles, width):
    """Wide (16:9) tiles side by side under their heads, `width` pixels wide, on white."""
    n = len(tiles)
    tw = (width - (n - 1) * GAP) // n
    th = round(tw * tiles[0].shape[0] / tiles[0].shape[1])
    canvas = Image.new("RGB", (width, HEAD + th), "white")
    draw = ImageDraw.Draw(canvas)
    bold, regular = font(0, 22), font(1, 16)
    for i, (tile, (name, sub)) in enumerate(zip(tiles, titles)):
        x = i * (tw + GAP)
        canvas.paste(Image.fromarray(tile).resize((tw, th), Image.LANCZOS), (x, HEAD))
        for text, f, y, colour in ((name, bold, 8, (11, 11, 11)), (sub, regular, 38, (82, 81, 78))):
            w = draw.textlength(text, font=f)
            draw.text((x + (tw - w) / 2, y), text, font=f, fill=colour)
    return canvas


def write(frames, stem, fps):
    W, H = frames[0].size
    vw = cv2.VideoWriter(stem + ".mp4", cv2.VideoWriter_fourcc(*"mp4v"), fps, (W - W % 2, H - H % 2))
    for f in frames:
        vw.write(cv2.cvtColor(np.asarray(f), cv2.COLOR_RGB2BGR)[:H - H % 2, :W - W % 2])
    vw.release()
    pal = frames[len(frames) // 2].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    gif = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    gif[0].save(stem + ".gif", save_all=True, append_images=gif[1:], duration=int(1000 / fps), loop=0, optimize=True)
    print(stem, "%d frames, %dx%d" % (len(frames), W, H))


def main_orbit(a):
    plain = orbit_frames(os.path.join(a.root, "orbit", a.label, a.den + "_m0"))
    mut = orbit_frames(os.path.join(a.root, "orbit", a.label, a.den + "_m5"))
    n = min(len(plain), len(mut))
    if n == 0:
        raise SystemExit("no orbit frames for %s %s" % (a.label, a.den))
    shape = plain[0].shape[:2]
    ref = art.reference(a.root, a.label)
    mask = np.load(os.path.join(a.root, a.label, "noreuse", "c.medium.npy"))
    show = ff.display(a.label, ref, mask)  # the paper's exposure for the setup; the view changes, the scale does not
    rgb = lambda img: (np.clip(show(img), 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8)  # noqa: E731
    refs = orbit_reference(os.path.join(a.root, "orbit", a.label, "ref"), shape)
    if refs:
        n = min(n, len(refs))
    titles = orbit_heads(a.den, reference=bool(refs))
    y0, y1, x0, x1 = content_box([rgb(f) for f in plain[:n:8]])
    cut = lambda img: rgb(img)[y0:y1, x0:x1]  # noqa: E731
    frames = [compose_wide([cut(plain[t]), cut(mut[t])] + ([cut(refs[t])] if refs else []), titles, a.width)
              for t in range(n)]
    stem = a.out or os.path.join(a.root, "figs", "readme_orbit_%s_%s" % (a.label, a.den))
    write(frames, stem, a.fps)
    if a.gif_width:  # a lighter GIF for the README: narrower, every second frame
        small = [f.resize((a.gif_width, round(f.size[1] * a.gif_width / f.size[0])), Image.LANCZOS) for f in frames[::2]]
        pal = small[len(small) // 2].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        g = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in small]
        g[0].save(stem + "_small.gif", save_all=True, append_images=g[1:], duration=int(2000 / a.fps), loop=0,
                  optimize=True)


def content_box(frames, threshold=8, pad=0.04):
    """(y0, y1, x0, x1): where any of `frames` (8-bit RGB) is brighter than `threshold`, padded by `pad` of the
    frame, inside it -- the medium's extent over the whole orbit."""
    lit = np.zeros(frames[0].shape[:2], bool)
    for f in frames:
        lit |= f.max(axis=2) > threshold
    ys, xs = np.nonzero(lit)
    h, w = lit.shape
    py, px = int(pad * h), int(pad * w)
    return max(0, ys.min() - py), min(h, ys.max() + 1 + py), max(0, xs.min() - px), min(w, xs.max() + 1 + px)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("label")
    ap.add_argument("den", choices=("rr", "optix"))
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--out")
    ap.add_argument("--orbit", action="store_true")
    ap.add_argument("--gif-width", type=int, default=0)
    a = ap.parse_args(argv)
    if a.orbit:
        return main_orbit(a)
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
