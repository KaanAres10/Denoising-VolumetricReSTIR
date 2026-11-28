"""The project page's figures as pieces the page lays out itself (user-asked 2026-11-28), from the same runs, crops,
colour scales and numbers as the paper's figures (five_figures.py, chat_maps.py):
- per setup (the teaser's, the cathedral, the lanterns, the sunset): the reference's whole frame, the box, and per
  denoiser the box plain, with five mutations and in the reference, and the two signed error maps;
- the cover: the swarm through DLSS RR, plain, five mutations and the reference, its whole medium and the zoom;
- the swarm's mutation counts through OptiX and DLSS RR, each count's crop and error map;
- where the blotches live: the swarm's raw frame, its brightness error and the part of it in c_hat, per config;
- the history chart's numbers per setup.
Images go to <out>/<name>.{jpg,png}; everything the page needs to know goes to <out>/web_figures.json.

    python web_figures.py <outputs/decorr> <site>/images/denoising-volumetricrestir/web
"""
import argparse
import json
import os
import sys

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import five_figures as ff  # noqa: E402

SETUPS = {"cathedral": "bunnycathedral_d0.3", "lanterns": "bunnylanterns", "sunset": "wdassunset_g0.85"}
OUTSIDE = tuple(int(ff.OUTSIDE[i:i + 2], 16) for i in (1, 3, 5))  # RGB


def error_rgb(e, lim):
    """A signed error map as 8-bit RGB on the paper's scale: RdBu_r over [-lim, lim], OUTSIDE where e is nan."""
    import matplotlib
    cmap = matplotlib.colormaps["RdBu_r"]
    t = np.clip((np.nan_to_num(e) + lim) / (2 * lim), 0, 1)
    rgb = (cmap(t)[..., :3] * 255 + 0.5).astype(np.uint8)
    rgb[np.isnan(e)] = OUTSIDE
    return rgb


def shown_rgb(show, img):
    """A display function's output (BGR floats in [0, 1], as the figures draw them) as 8-bit RGB."""
    return (np.clip(show(img), 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8) if img.ndim == 3 else img


def save(out, name, rgb, jpg=False):
    path = os.path.join(out, name + (".jpg" if jpg else ".png"))
    bgr = np.ascontiguousarray(rgb[..., ::-1])
    cv2.imwrite(path, bgr, [cv2.IMWRITE_JPEG_QUALITY, 90] if jpg else [cv2.IMWRITE_PNG_COMPRESSION, 9])
    return os.path.basename(path)


def change(m0, m5):
    return round(100 * (m5 / m0 - 1))


def setup_pieces(root, results, label, key, out):
    """The page's per-setup figure: the reference's whole frame with the box, then per denoiser plain, + 5 mutations,
    the reference crop and the two error maps."""
    p = ff.panel(root, results, label)
    maps, lim = ff.error_crops(p)
    y, x, s = p.box
    c = results[label]["histories"]["c200"]
    h, w = p.ref.shape[:2]
    info = {"label": label, "width": w, "height": h, "box": [int(y), int(x), int(s)], "limit": lim,
            "whole": save(out, key + "_whole", shown_rgb(p.show, p.ref), jpg=True),
            "ref": save(out, key + "_ref", shown_rgb(p.show, p.ref[y:y + s, x:x + s])), "denoisers": {}}
    for d in ff.DENOISERS:
        m0, m5 = c["m0"][d]["mean"], c["m5"][d]["mean"]
        info["denoisers"][d] = {
            "m0": m0, "m5": m5, "change": change(m0, m5),
            "plain": save(out, "%s_%s_m0" % (key, d), shown_rgb(p.show, p.imgs[d][0][y:y + s, x:x + s])),
            "mut": save(out, "%s_%s_m5" % (key, d), shown_rgb(p.show, p.imgs[d][1][y:y + s, x:x + s])),
            "err_plain": save(out, "%s_%s_e0" % (key, d), error_rgb(maps[d][0], lim)),
            "err_mut": save(out, "%s_%s_e5" % (key, d), error_rgb(maps[d][1], lim))}
    return info


def cover_pieces(root, results, out):
    label, den, (zy, zx, zs) = ff.COVER
    p = ff.panel(root, results, label)
    vy, vx, vs = ff.cover_view(p.mask)
    c = results[label]["histories"]["c200"]
    info = {"label": label, "denoiser": den, "view": [vy, vx, vs], "zoom": [zy, zx, zs],
            "m0": c["m0"][den]["mean"], "m5": c["m5"][den]["mean"],
            "change": change(c["m0"][den]["mean"], c["m5"][den]["mean"])}
    for name, img in (("plain", p.imgs[den][0]), ("mut", p.imgs[den][1]), ("ref", p.ref)):
        info[name + "_view"] = save(out, "cover_%s_view" % name, shown_rgb(p.show, img[vy:vy + vs, vx:vx + vs]), jpg=True)
        info[name + "_zoom"] = save(out, "cover_%s_zoom" % name, shown_rgb(p.show, img[zy:zy + zs, zx:zx + zs]), jpg=True)
    return info


def counts_pieces(root, out):
    """chat_maps.counts_denoiser_figure's crops: per count and denoiser the crop, its brightness error, and for RR the
    error with its overall darkening divided out; relMSE in the medium and the mean brightness against the reference."""
    import artifacts as art
    import chat_maps as cm
    import equal_time_table as et
    label = cm.LABEL
    y0, y1, x0, x1 = 120, 330, 300, 680
    med = np.load(os.path.join(root, label, "noreuse", "c.medium.npy"))
    ref = art.reference(root, label)
    lum = cm.LUM[::-1]
    ref_y = ref @ lum
    g = lambda a: cv2.GaussianBlur(np.where(med, a, 0.0), (0, 0), 1.5) / np.maximum(cv2.GaussianBlur(med.astype(float), (0, 0), 1.5), 1e-3)  # noqa: E731
    gr = g(ref_y)
    ok = med & (gr > 0)
    err = lambda img: np.where(ok, np.log(np.maximum(g(img @ lum), 1e-9) / np.where(ok, gr, 1)), np.nan)  # noqa: E731
    k = np.percentile(ref[y0:y1, x0:x1], 99.5)
    tone = lambda img: (np.clip(img[y0:y1, x0:x1] / k, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)  # noqa: E731
    info = {"counts": list(cm.COUNTS), "ref": save(out, "counts_ref", tone(ref)), "limit": 0.8, "denoisers": {}}
    for den, name in (("den_optix", "optix"), ("den_rr", "rr")):
        rows = {}
        for n in cm.COUNTS:
            cfg = "%s_c200_m%d" % (den, n)
            d = os.path.join(root, label, cfg)
            img = (art.kept_all(d) or [None])[0] if os.path.exists(os.path.join(d, "c.corr.json")) else None
            if img is None:
                continue
            ratio = float((img @ lum)[med].mean() / ref_y[med].mean())
            rel = (et.scores(root, label, ("%s_c200_noreuse" % den, "%s_c200_m0" % den, cfg)) or {}).get(cfg)
            row = {"relmse": float(rel[0]) if rel is not None else None, "mean": ratio,
                   "img": save(out, "counts_%s_%d" % (name, n), tone(img)),
                   "err": save(out, "counts_%s_%d_e" % (name, n), error_rgb(err(img)[y0:y1, x0:x1], 0.8))}
            if name == "rr":
                row["err_matched"] = save(out, "counts_%s_%d_em" % (name, n), error_rgb(err(img / ratio)[y0:y1, x0:x1], 0.8))
            rows[str(n)] = row
        info["denoisers"][name] = rows
    return info


def chat_pieces(root, out):
    """chat_maps.figure's tiles per config: the raw frame, its brightness error log(Y / ref) and the part in c_hat."""
    import chat_maps as cm
    label = cm.LABEL
    med = np.load(os.path.join(root, label, "noreuse", "c.medium.npy"))
    ref = cv2.imread(os.path.join(root, label, "ref", "c.Accum.output.2047.exr"), cv2.IMREAD_UNCHANGED)[..., :3]
    ref_y = cv2.GaussianBlur(ref.astype(np.float64) @ cm.LUM, (0, 0), 1.0)
    y0, y1, x0, x1 = 120, 330, 300, 680
    g = lambda a: cv2.GaussianBlur(np.where(med, a, 0.0), (0, 0), 3) / np.maximum(cv2.GaussianBlur(med.astype(float), (0, 0), 3), 1e-3)  # noqa: E731
    gr = g(ref_y)
    ok = med & (gr > 0)
    configs, k = [], None
    for cfg, name in cm.CONFIGS:
        d = os.path.join(root, label, cfg)
        if not os.path.exists(os.path.join(d, "c.corr.json")):
            continue
        img, chat = cm.frames(d)[0]
        k = k if k is not None else np.percentile(img[y0:y1, x0:x1], 99.5)
        y = img @ cm.LUM
        ey = np.where(ok, np.log(np.maximum(g(y), 1e-9) / np.where(ok, gr, 1)), np.nan)
        ec = np.where(ok, np.log(np.maximum(g(chat), 1e-9) / np.where(ok, gr, 1)), np.nan)
        raw = (np.clip(img[y0:y1, x0:x1, ::-1] / k, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
        configs.append({"config": cfg, "name": name, "raw": save(out, "chat_%s_raw" % cfg, raw),
                        "err": save(out, "chat_%s_err" % cfg, error_rgb(ey[y0:y1, x0:x1], 0.8)),
                        "chat": save(out, "chat_%s_chat" % cfg, error_rgb(ec[y0:y1, x0:x1], 0.8))})
    return {"limit": 0.8, "configs": configs}


def history_numbers(results):
    """Per complete setup and denoiser: relMSE with five mutations over without at the shipped cap and at M cap 200, and
    M cap 200 with mutations over plain at the shipped cap (the history chart's dots)."""
    rows = []
    for label in results:
        if not (ff.complete(results, label) and ff.complete(results, label, "ship")):
            continue
        h = results[label]["histories"]
        rows.append({"label": label, "ratios": {d: {
            "ship": h["ship"]["m5"][d]["mean"] / h["ship"]["m0"][d]["mean"],
            "c200": h["c200"]["m5"][d]["mean"] / h["c200"]["m0"][d]["mean"],
            "long_vs_ship": h["c200"]["m5"][d]["mean"] / h["ship"]["m0"][d]["mean"]} for d in ff.DENOISERS}})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("out")
    a = ap.parse_args(argv)
    with open(os.path.join(a.root, "five_denoisers", "results.json")) as fh:
        results = json.load(fh)
    os.makedirs(a.out, exist_ok=True)
    data = {"denoisers": list(ff.DENOISERS), "names": ff.NAMES, "setups": {}}
    teaser = ff.teaser_setup(results)
    for key, label in [("slats", teaser)] + list(SETUPS.items()):
        print("setup", key, label, flush=True)
        data["setups"][key] = setup_pieces(a.root, results, label, key, a.out)
    print("cover", flush=True)
    data["cover"] = cover_pieces(a.root, results, a.out)
    print("counts", flush=True)
    data["counts"] = counts_pieces(a.root, a.out)
    print("chat", flush=True)
    data["chat"] = chat_pieces(a.root, a.out)
    data["history"] = history_numbers(results)
    with open(os.path.join(a.out, "web_figures.json"), "w") as fh:
        json.dump(data, fh, indent=1)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
