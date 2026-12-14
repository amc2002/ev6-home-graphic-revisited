"""Pictures drawn from scratch for the public package, so it carries no stock Kia pixels.

The upstream frames take their Range box from the stock launcher frames (upstream art/frames.py, "Range box copied
from the matching stock frame") and their charging bolt from the stock launcher (upstream art/build_frames.py). This
module draws both again with Pillow: a rounded box and a lightning bolt, sized and coloured to match what the 1.2.0
package showed (measured 2026-12-14 from the 1.2.0 frames). Nothing here reads a stock or upstream picture.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 8                                    # supersampling for smooth edges

# ---------- Range box (home widget, 798x318 frames) ----------
# Opaque rounded box x 577..776, y 202..290 (measured), 9 px corners, 1 px edge, a 2 px line across the middle that
# fades out at both ends, soft black shadow (alpha about 45 at the edge, gone after about 10 px).
BOX = (577, 202, 777, 291)                # x0, y0, x1, y1 (x1, y1 exclusive)
BOX_R = 9
BOX_LOOK = {
    'night': {'fill': (57, 57, 61), 'edge': (104, 104, 112), 'line': (102, 106, 111)},
    'day': {'fill': (255, 255, 255), 'edge': (213, 213, 213), 'line': (198, 207, 209)},
}
LINE_Y = (240, 242)                       # rows 240 and 241
LINE_X = (583, 640, 705, 748)             # fade in 583..640, full 640..705, fade out 705..748
CLIP_X = 577                              # the box column starts here; nothing is drawn left of it


def _rounded_mask(size, box, r, grow=0):
    W, H = size
    m = Image.new('L', (W * SS, H * SS), 0)
    x0, y0, x1, y1 = box
    ImageDraw.Draw(m).rounded_rectangle([((x0 - grow) * SS, (y0 - grow) * SS), ((x1 + grow) * SS - 1, (y1 + grow) * SS - 1)],
                                        radius=(r + grow) * SS, fill=255)
    return m.resize(size, Image.LANCZOS)


def _smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def range_box(mode, size=(798, 318)):
    """The Range box as an RGBA layer the size of a widget frame (transparent elsewhere)."""
    W, H = size
    look = BOX_LOOK[mode]
    inner = np.array(_rounded_mask(size, BOX, BOX_R)).astype(float) / 255
    smaller = np.array(_rounded_mask(size, (BOX[0] + 1, BOX[1] + 1, BOX[2] - 1, BOX[3] - 1), BOX_R - 1)).astype(float) / 255
    edge = np.clip(inner - smaller, 0, 1)

    sh = _rounded_mask(size, (BOX[0], BOX[1] + 2, BOX[2], BOX[3] + 2), BOX_R, grow=1).filter(ImageFilter.GaussianBlur(3.5))
    sh = np.array(sh).astype(float) / 255 * 0.19     # alpha about 45 at the edge
    sh[:, :CLIP_X] = 0

    rgb = np.zeros((H, W, 3))
    rgb[:] = look['fill']
    xs = np.arange(W, dtype=float)
    a, b, c, d = LINE_X
    prof = np.minimum(_smooth((xs - a) / (b - a)), _smooth((d - xs) / (d - c)))
    for y in range(*LINE_Y):
        rgb[y] = rgb[y] * (1 - prof[:, None]) + np.array(look['line'], float) * prof[:, None]
    rgb = rgb * (1 - edge[..., None]) + np.array(look['edge'], float) * edge[..., None]

    # box over its shadow (premultiplied "over")
    al = inner + sh * (1 - inner)
    col = (rgb * inner[..., None]) / np.maximum(al, 1e-6)[..., None]
    out = np.dstack([col, al * 255]).round().clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, 'RGBA')


# ---------- Charging bolt ----------
# A plain lightning bolt (six points, unit box), white, teal glow, then the 1.2.0 1 px neon green outline.
BOLT_PTS = [(0.80, 0.0), (0.0, 0.47), (0.43, 0.47), (0.20, 1.0), (1.0, 0.50), (0.57, 0.50)]
GLOW_RGB = (105, 209, 208)                 # measured glow colour of the 1.2.0 bolt
GLOW_MAX = 0.42                            # peak glow alpha, about 85 / 255 at the outline (measured 90th pct)
OUTLINE_RGB = (182, 237, 60)               # = build_black.BOLT_OUTLINE (option E)
BOLT_PNG = ((348, 99), (226.5, 48.5), 34)  # widget overlay: size, bolt centre, bolt height (v2, approved 2026-12-14)


def outline(img, rgb=OUTLINE_RGB, px=1):
    """1 px line round the solid core (alpha > 200): same rule as build_black.outline_bolt."""
    a = np.array(img.convert('RGBA')).astype(float)
    core = Image.fromarray(((a[..., 3] > 200) * 255).astype(np.uint8))
    ring = np.clip(np.array(core.filter(ImageFilter.MaxFilter(2 * px + 1))).astype(float) / 255 - np.array(core).astype(float) / 255, 0, 1)
    a[..., :3] = a[..., :3] * (1 - ring[..., None]) + np.array(rgb, float) * ring[..., None]
    a[..., 3] = np.maximum(a[..., 3], ring * 255)
    return Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA')


def bolt(size, centre, height, glow=2.2):
    """RGBA picture `size` with a bolt `height` px tall (white core) centred at `centre`, glow and outline included."""
    W, H = size
    h = float(height); w = h * 0.86
    x0, y0 = centre[0] - w / 2, centre[1] - h / 2
    pts = [((x0 + px * w) * SS, (y0 + py * h) * SS) for px, py in BOLT_PTS]
    m = Image.new('L', (W * SS, H * SS), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    core = np.array(m.resize(size, Image.LANCZOS)).astype(float) / 255
    g = Image.fromarray((core * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(glow))
    g = np.array(g).astype(float) / 255 * GLOW_MAX
    al = core + g * (1 - core)
    rgb = (np.array((255, 255, 255), float) * core[..., None] + np.array(GLOW_RGB, float) * (g * (1 - core))[..., None]) \
        / np.maximum(al, 1e-6)[..., None]
    img = Image.fromarray(np.dstack([rgb, al * 255]).round().clip(0, 255).astype(np.uint8), 'RGBA')
    return outline(img)


# ---------- Rear wheel well (EV screen, day theme) ----------
# design note 2026-12-14: the light version "should have the SAME darkened inner fender well and the SAME outline for the
# fender body" as the night version in the repo (which is correct). The body picture is the same in both themes: at the
# rear arch it has a dark inner-fender band from the tyre out to the fender outline (a bright wireframe line), but parts
# of that band are see-through (a clear notch at about 1:30, part-clear pixels on the door side). On the dark night
# background they read black; on the light day background the light shows through (the "coloring" and the "jaggies").
# Fix: find the art's own fender outline on each ray from the rear tyre, and make everything between the tyre and that
# outline look exactly as at night (the picture over NIGHT_BG, opaque). The outline and everything outside it keep
# their original bytes. No edge is drawn or invented here. (Earlier tries with drawn edges were rejected.)
# Rear wheel only, day pictures only. "DO NOT CHANGE THE FRONT WHEELS/TYRES" (design note): the front is never touched.
NIGHT_BG = (10, 10, 12)
WELL_DEG = (-100.0, 15.0)        # where the art has the dark band (outside this range it has none)
LINE_LUM = 44                    # the fender outline at night is a ridge brighter than this (band: 0-37)


def _tyres(a, n=2, min_px=1500):
    from scipy import ndimage as ndi
    lab, k = ndi.label(a[..., 3] >= 250)
    if not k:
        return []
    sizes = ndi.sum(np.ones(lab.shape), lab, range(1, k + 1))
    out = []
    for j in np.argsort(sizes)[::-1][:n]:
        if sizes[j] < min_px:
            break
        ys, xs = np.nonzero(lab == j + 1)
        out.append((xs.mean(), ys.mean(), (xs.max() - xs.min() + 1) / 2, (ys.max() - ys.min() + 1) / 2))
    return out


def _night(f):
    al = f[..., 3:4] / 255
    return f[..., :3] * al + np.array(NIGHT_BG, float) * (1 - al)


def fender_outline(body):
    """(cx, cy, rx, ry, degs, r_line): the rear tyre and, per angle, the radius (tyre radii) of the art's fender
    outline, found as the first bright ridge past the tyre in the picture as it looks at night."""
    a = np.array(body.convert('RGBA')).astype(float)
    cx, cy, rx, ry = sorted(_tyres(a), key=lambda w: w[0])[0]
    lum = _night(a) @ np.array([0.299, 0.587, 0.114])
    H, W = lum.shape
    def samp(r, t):
        x, y = cx + r * rx * np.cos(t) - 0.5, cy + r * ry * np.sin(t) - 0.5
        x0, y0 = int(np.floor(x)), int(np.floor(y)); fx, fy = x - x0, y - y0
        if not (0 <= x0 < W - 1 and 0 <= y0 < H - 1): return 0.0
        v = lum[y0:y0 + 2, x0:x0 + 2]
        return v[0, 0] * (1 - fx) * (1 - fy) + v[0, 1] * fx * (1 - fy) + v[1, 0] * (1 - fx) * fy + v[1, 1] * fx * fy
    degs = np.arange(WELL_DEG[0], WELL_DEG[1] + 0.01, 0.5); rl = []
    for dg in degs:
        t = np.radians(dg); rr = np.arange(0.97, 1.30, 0.005); v = np.array([samp(r, t) for r in rr])
        hit = None
        for k in range(1, len(v) - 1):
            if v[k] >= LINE_LUM and v[k] >= v[k - 1] and v[k] >= v[k + 1]:
                hit = rr[k]; break
        rl.append(hit if hit is not None else np.nan)
    rl = np.array(rl)
    good = ~np.isnan(rl)
    rl = np.interp(degs, degs[good], rl[good])
    pad = 3; rp = np.concatenate([rl[:1].repeat(pad), rl, rl[-1:].repeat(pad)])
    rl = np.array([np.median(rp[i:i + 2 * pad + 1]) for i in range(len(rl))])     # one stray ray cannot jag it
    return cx, cy, rx, ry, degs, rl


def rear_well(body, report=None):
    """The day-theme EV body with the rear inner fender well as at night (see above). Every pixel outside the band
    between the rear tyre and its fender outline keeps its original bytes."""
    a = np.array(body.convert('RGBA')); f = a.astype(float)
    H, W = a.shape[:2]
    cx, cy, rx, ry, degs, rl = fender_outline(body)
    yy, xx = np.mgrid[0:H, 0:W]
    t = np.arctan2((yy + 0.5 - cy) / ry, (xx + 0.5 - cx) / rx); dg = np.degrees(t)
    r = np.hypot((xx + 0.5 - cx) / rx, (yy + 0.5 - cy) / ry)
    on = (dg >= degs[0]) & (dg <= degs[-1])
    line = np.interp(np.clip(dg, degs[0], degs[-1]), degs, rl)
    band = on & (r >= 0.9) & (r < line - 0.02)          # up to, not including, the outline
    out = np.concatenate([_night(f), np.full((H, W, 1), 255.0)], axis=2)
    res = np.where(band[..., None], out.round().clip(0, 255), f).astype(np.uint8)
    if report is not None:
        ch = band & (a[..., 3] < 255); ys, xs = np.nonzero(ch)
        report.append(f'rear tyre ({cx:.1f},{cy:.1f}) {rx:.1f}x{ry:.1f}; outline r {rl.min():.3f}..{rl.max():.3f}; '
                      f'band {int(band.sum())} px, of which see-through (changed) {int(ch.sum())}'
                      + (f', x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}' if len(xs) else ''))
    return Image.fromarray(res, 'RGBA')


# ---------- Rear spoiler shadow (EV screen, day theme) ----------
# design note 2026-12-14: the white bar at the top of the rear window "doesn't belong there"; "It's a shadow in the night
# version, which is correct"; "It should be a shadow in the light version as well, just not as dark".
# Measured: under the rear spoiler lip the body picture is fully see-through (enclosed gaps, alpha < 60: 482 px at
# x 64-134, y 53-70, plus 16 px at x 134-145). At night the dark background fills them (a shadow); in day the light
# background does (the white bar). Fix: those gaps, and their part-clear edge pixels, are filled as a shadow: the
# picture over SHADOW_BG(darkness) = between the day and the night background. Nothing outside the spoiler area moves.
SPOILER_BOX = (60, 50, 150, 92)            # x0, y0, x1, y1: the spoiler gap and the strip below it (front never touched)
DAY_BG = (236, 238, 242)
SHADOW_ALPHA = 130                          # see-through-ness that takes shadow: alpha 0 full, alpha >= 130 none


def spoiler_shadow(body, darkness, report=None):
    """`body` with the see-through parts under the rear spoiler shaded like the night version, lighter. Inside the car's
    outline and SPOILER_BOX only, each pixel is shown over a background moved from the day colour towards the night
    colour by darkness * w, w = 1 for a fully clear pixel, falling to 0 at alpha SHADOW_ALPHA (smooth edges, glass and
    body untouched). darkness 1 = as dark as at night. Pixels outside keep their original bytes. (Try 1, a hard fill of
    the clear gap only, gave a stepped edge and missed the part-clear strip below: replaced.)"""
    from scipy import ndimage as ndi
    a = np.array(body.convert('RGBA')); f = a.astype(float)
    inside = ndi.binary_fill_holes(a[..., 3] >= 30)            # the car's outline: nothing outside the car changes
    x0, y0, x1, y1 = SPOILER_BOX
    box = np.zeros(inside.shape, bool); box[y0:y1, x0:x1] = True
    w = np.clip((SHADOW_ALPHA - f[..., 3]) / SHADOW_ALPHA, 0, 1) * (inside & box)
    m = w > 0
    day, night = np.array(DAY_BG, float), np.array(NIGHT_BG, float)
    bgc = day + (darkness * w)[..., None] * (night - day)
    al = f[..., 3:4] / 255
    shade = np.concatenate([f[..., :3] * al + bgc * (1 - al), np.full(al.shape, 255.0)], axis=2)
    res = np.where(m[..., None], shade.round().clip(0, 255), f).astype(np.uint8)
    if report is not None:
        ys, xs = np.nonzero(m)
        report.append(f'spoiler shadow: {int(m.sum())} px, x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}, '
                      f'darkness {darkness}')
    return Image.fromarray(res, 'RGBA')
