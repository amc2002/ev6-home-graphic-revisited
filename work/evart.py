"""Small art helpers for the EV-screen body picture (used by build_evmain.py).

On the EV screen the car sits on a road that glows. The source art was cut out from a dark studio floor, which
left three things that are wrong on a glowing road (design note 2026-12-11, after the 1.1.0 car test):
  - the lighter band on each tyre's outer edge is half see-through, so the road's blue shows on the tyre ("shine");
  - a thin see-through sliver between the wheel-well shadow and the arch lip;
  - the black shadow the car cast on the studio floor.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BLACK = 8          # mean colour at or below this = the cut-out's "shadow" class (pure black, any opacity)


def _arr(im):
    return np.array(im.convert('RGBA')).astype(float)


def _img(a):
    return Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA')


def fade(layer, opacity):
    """The layer with its opacity multiplied; colour untouched."""
    a = _arr(layer)
    a[..., 3] *= opacity
    return _img(a)


def solid_tyres(car, wheels, backdrop=(20, 23, 30), scale=1.0):
    """Make each tyre solid right to its edge. wheels: [(cx, cy, rx, ry)] tyre ellipses in picture pixels.
    A see-through tyre pixel gets the colour it showed on the art's own dark backdrop, so the tyre looks as drawn."""
    a = _arr(car); h, w = a.shape[:2]; ss = 4
    m = Image.new('L', (w * ss, h * ss), 0); d = ImageDraw.Draw(m)
    for cx, cy, rx, ry in wheels:
        d.ellipse([(cx - rx * scale) * ss, (cy - ry * scale) * ss, (cx + rx * scale) * ss, (cy + ry * scale) * ss], fill=255)
    k = np.array(m.resize((w, h), Image.BOX)).astype(float) / 255     # area average: exactly 1 inside, soft edge
    # = the picture laid over a backdrop-coloured tyre shape: solid pixels are untouched, see-through ones fill in
    op = a[..., 3:4] / 255; k3 = k[..., None]
    out = op + k3 * (1 - op)
    a[..., :3] = np.where(out > 0, (a[..., :3] * op + np.array(backdrop, float) * k3 * (1 - op)) / np.maximum(out, 1e-6), a[..., :3])
    a[..., 3] = out[..., 0] * 255
    return _img(a)


def fill_wheel_wells(car, wheels, reach=1.40, start=1.30, alpha=0.92):
    """Close the see-through sliver between the wheel-well shadow and the arch lip.
    Along every ray out of a wheel: the first run of black pixels that begins within `start` tyre radii and ends at
    solid coloured body (the arch lip) is wheel well, and is made nearly solid. A black run that never meets body is
    the ground shadow and is left alone. Coloured pixels are never changed. -> (picture, pixels changed)"""
    a = _arr(car); h, w = a.shape[:2]
    op = a[..., 3] / 255.0; mean = a[..., :3].mean(2)
    black = mean <= BLACK
    lip = (~black) & (op > 0.6) & (mean > 20)
    mask = np.zeros((h, w), bool)
    ts = np.arange(0.98, reach, 0.004)
    for cx, cy, rx, ry in wheels:
        for th in np.radians(np.arange(0, 360, 0.2)):
            xs = np.rint(cx + rx * ts * np.cos(th)).astype(int); ys = np.rint(cy + ry * ts * np.sin(th)).astype(int)
            ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
            xs, ys, tt = xs[ok], ys[ok], ts[ok]
            if not len(xs):
                continue
            b = black[ys, xs]
            if not b.any():
                continue
            i0 = int(np.argmax(b))
            if tt[i0] > start:
                continue
            rest = np.nonzero(~b[i0:])[0]
            if not len(rest):
                continue                                    # black all the way out: ground shadow, not a wheel well
            j = i0 + int(rest[0])
            if not lip[ys[j:j + 8], xs[j:j + 8]].any():     # what ends the black run must be solid coloured body
                continue
            mask[ys[i0:j], xs[i0:j]] = True
    change = mask & black & (op < alpha)
    a[..., 3] = np.where(change, alpha * 255, a[..., 3])
    return _img(a), int(change.sum())


def _wheel_r(shape, wheels):
    """Per pixel: distance from the nearest wheel centre, in tyre radii (1.0 = the tyre's edge)."""
    h, w = shape; yy, xx = np.mgrid[0:h, 0:w].astype(float)
    r = np.full((h, w), np.inf)
    for cx, cy, rx, ry in wheels:
        r = np.minimum(r, np.hypot((xx - cx) / rx, (yy - cy) / ry))
    return r


def close_tyre_seam(car, wheels, backdrop=(20, 23, 30), inner=0.96, outer=1.15, size=5):
    """Close a thin see-through seam right at each tyre's edge (the cut-out left one between the tyre and the body
    next to it). Only within `inner`..`outer` tyre radii, only seams thinner than `size` pixels with solid picture on
    both sides, and only ever by raising opacity. A pixel made more solid takes the colour it showed on the art's
    dark backdrop: the raw colour of a nearly invisible pixel is not reliable. -> (picture, pixels changed)"""
    a = _arr(car)
    al = Image.fromarray(a[..., 3].round().astype(np.uint8))
    closed = np.array(al.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))).astype(float)
    r = _wheel_r(a.shape[:2], wheels)
    change = (r >= inner) & (r <= outer) & (closed > a[..., 3])
    old = a[..., 3:4]; new = np.where(change, closed, a[..., 3])[..., None]
    mixed = (a[..., :3] * old + np.array(backdrop, float) * (new - old)) / np.maximum(new, 1e-6)
    a[..., :3] = np.where(change[..., None], mixed, a[..., :3])
    a[..., 3] = new[..., 0]
    return _img(a), int(change.sum())


SHADOW = 5.5       # the cast shadow is pure black (mean 0-5); the darkest tyre tread is mean 7-8 and solid


def remove_ground_shadow(car, wheels=()):
    """Remove the shadow the car cast on the studio floor. In every column, shadow-black pixels below the lowest
    visible part of the car (tyre or body) are ground and become fully see-through; black inside the car is kept.
    The tyre is NOT cut to its ellipse: in the lower front quarter the tread reaches about 1.10 tyre radii, and it
    is told from the shadow by colour (very dark grey and solid, against pure black and never solid). A soft tyre
    edge pixel that is part tyre, part shadow keeps only its tyre share. -> (picture, pixels changed)"""
    a = _arr(car); h, w = a.shape[:2]
    before = a[..., 3].copy()
    op = a[..., 3] / 255.0; mean = a[..., :3].mean(2)
    r = _wheel_r((h, w), wheels) if len(wheels) else np.full((h, w), np.inf)
    tyre = r <= 1.03
    part = ((mean > SHADOW) | tyre) & (op > 0.3)              # a visible part of the car
    rows = np.arange(h)[:, None]
    lowest = np.where(part.any(0), (part * rows).max(0), -1)  # per column; -1 = no car in this column
    ground = (mean <= SHADOW) & (op > 0) & (rows > lowest[None, :]) & ~tyre
    a[..., 3] = np.where(ground, 0, a[..., 3])
    yy = np.mgrid[0:h, 0:w][0].astype(float)
    for cx, cy, rx, ry in wheels:
        rr = np.hypot((np.mgrid[0:h, 0:w][1] - cx) / rx, (yy - cy) / ry)
        edge = (rr > 1.0) & (rr <= 1.3) & (yy > cy) & (a[..., 3] > 0) & (a[..., 3] < 250) & (mean < 10)
        a[..., 3] = np.where(edge, a[..., 3] * np.clip((mean - 4) / 6, 0, 1), a[..., 3])
    return _img(a), int((a[..., 3] != before).sum())


def trim_lower_front(car, wheels, limit=1.3, soft=0.05, dark=35):
    """Lower FRONT quarter of each wheel (the car faces right): end the tyre at its oval.
    upstream frames.py:69 forces every dark pixel within 1.12 tyre radii solid; the studio floor is dark, so the
    tyre carries a solid dark ring of floor. On the back half that zone also holds the real tread (the car is seen
    from behind), so it is left alone; on the lower front it is only floor and shadow (checked by eye on the
    source art, out-evmain/source_art_wheels.png) and reads as a dark bulge on a glowing road.
    Dark pixels (mean < `dark`) outside the oval, below hub level, out to `limit` radii go, with a soft edge of
    `soft` radii; coloured car body there (bumper, sill: mean 45+) is kept. -> (picture, pixels changed)"""
    a = _arr(car); h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(float); mean = a[..., :3].mean(2); before = a[..., 3].copy()
    for cx, cy, rx, ry in wheels:
        u = (xx - cx) / rx; r = np.hypot(u, (yy - cy) / ry)
        zone = (yy > cy) & (u > -0.5) & (r > 1.0) & (r <= limit) & (mean < dark) & (a[..., 3] > 0)
        # straight under the tyre there is only ground, so there everything outside the oval goes, whatever its
        # colour or opacity (faint leftovers showed as dots)
        under = (yy > cy + 0.7 * ry) & (np.abs(u) < 0.9) & (r > 1.0) & (r <= 1.8) & (a[..., 3] > 0)
        a[..., 3] = np.where(zone | under, a[..., 3] * np.clip(1 - (r - 1.0) / soft, 0, 1), a[..., 3])
    return _img(a), int((a[..., 3] != before).sum())


def _mix(a0, a1, wt):
    """a0 with a1 blended in by weight wt (0..1), in premultiplied colour; exactly a0 where wt is 0."""
    k = wt[..., None]
    p0, p1 = a0[..., :3] * a0[..., 3:4], a1[..., :3] * a1[..., 3:4]
    al = a0[..., 3:4] * (1 - k) + a1[..., 3:4] * k
    rgb = (p0 * (1 - k) + p1 * k) / np.maximum(al, 1e-6)
    out = np.dstack([np.where(al > 0, rgb, a0[..., :3]), al[..., 0]])
    return np.where(k == 0, a0, out)


def fix_front_of_wheels(car, wheels, backdrop=(20, 23, 30), reach=(2.0, 4.5), blend=0.1, taper=(-0.35, 0.0)):
    """The fixes above, but only on the FRONT half of each wheel (the car faces right). The back half of each wheel
    stays exactly as drawn (design note 2026-12-11).
      - tyre edge, seam and wheel well: TOP front quarter only; switched on across the wheel's centre line within
        `blend` tyre radii and switched off across hub level (0.2 radii);
      - lower front quarter: the tyre ends at its oval (trim_lower_front) and there is no cast shadow. Both come
        in gradually BEHIND the centre line (taper[0]..taper[1] tyre radii), so they are complete from the tyre's
        lowest point forward and the back half's shadow fades out under the tyre. History: a hard switch ahead of
        the centre line left a dark remnant under the tyre; a 0.7-radius taper ahead of it, and not trimming at
        all, each left the dark bulge that kept being pointed out; a 0.12-radius ramp ended in a square corner.
      - the shadow stays away out to reach[0] radii and returns slowly by reach[1], so the next wheel's back half
        is as drawn."""
    a0 = _arr(car)
    h, w = a0.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(float)
    edged = solid_tyres(car, wheels, backdrop)
    edged, _ = close_tyre_seam(edged, wheels, backdrop)
    edged, _ = fill_wheel_wells(edged, wheels)
    w_edge = np.zeros((h, w)); w_sh = np.zeros((h, w))
    for cx, cy, rx, ry in wheels:
        u = (xx - cx) / rx
        r = np.hypot(u, (yy - cy) / ry)
        # tyre edge / seam / wheel-well fixes are for the TOP front quarter only (the wheel well). Below hub level they
        # turned the see-through body beside the tyre solid: the dark tab in front of each tyre (2026-12-12).
        fast = np.clip(u / blend, 0, 1) * np.clip((0.1 - (yy - cy) / ry) / 0.2, 0, 1)
        t = np.clip((u - taper[0]) / (taper[1] - taper[0]), 0, 1); slow = t * t * (3 - 2 * t)
        w_edge = np.maximum(w_edge, fast * np.clip((2.0 - r) / 0.5, 0, 1))
        w_sh = np.maximum(w_sh, slow * np.clip((reach[1] - r) / (reach[1] - reach[0]), 0, 1))
    a1 = _mix(a0, _arr(edged), w_edge)
    clear, _ = trim_lower_front(_img(a1), wheels)
    clear, _ = remove_ground_shadow(clear, wheels)
    return _img(_mix(a1, _arr(clear), w_sh))


# ---------------------------------------------------------------------------------------------------------------
# "Really, the artwork is the clue here" (design note 2026-12-12): tell rubber from floor by the art's own colours.
# Measured on upstream/gen_d1_try3.jpg: tyre rubber and tread are neutral (R = G = B; blue-minus-red 0, at most 6 on
# a reflection); the studio floor is blue-grey (20, 23, 30) and keeps that tint in shadow (12, 12, 16). upstream
# frames.py:69 made every DARK pixel within 1.12 tyre radii solid, so each tyre carried a solid ring of shadowed
# floor. Deciding by tint gives the tyre's true outline all round (tread on the back side included) and leaves the
# art's own soft shadow under it.

def rubber_weight(rgb):
    """1 where a pixel is neutral (rubber, rim metal, white lines), 0 where it is blue-tinted (floor, shadow on the
    floor, the car's glass body). tint = (blue - red) / brightness: rubber <= 0.2, floor and its shadow >= 0.3."""
    rgb = np.asarray(rgb, float)
    lum = rgb.mean(-1)
    tint = (rgb[..., 2] - rgb[..., 0]) / np.maximum(lum, 4.0)
    return np.clip((0.26 - tint) / 0.06, 0.0, 1.0)


def _gauss(a, sigma):
    r = max(1, int(round(3 * sigma))); x = np.arange(-r, r + 1); k = np.exp(-x * x / (2.0 * sigma * sigma)); k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode='edge'), k, mode='valid'), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode='edge'), k, mode='valid'), 1, a)


def wheel_solidity(rgb, inner, outer, sigma=1.2):
    """How solid each pixel near a wheel should be. inner = mask of the wheel's core (always solid); outer = mask of
    the zone around it in which a pixel is solid only if it is rubber by colour. The colour is lightly smoothed first
    (the art is a JPEG; at these dark levels single pixels are noisy)."""
    rgb = np.asarray(rgb, float)
    sm = np.dstack([_gauss(rgb[..., c], sigma) for c in range(3)])
    return np.maximum(np.asarray(inner, float), np.asarray(outer, float) * rubber_weight(sm))


def art_matte(frames):
    """A replacement for frames.matte that cuts the wheels out by rubber-versus-floor. It calls the upstream matte
    with its wheel masks switched off (the plain cut-out), then makes solid exactly the pixels wheel_solidity names:
    the core of each wheel (0.9 radii, as upstream) and, out to 1.12 radii, whatever is rubber by colour."""
    orig, wheel_mask = frames.matte, frames.wheel_mask

    def matte(a):
        frames.wheel_mask = lambda scale=1.0: np.zeros(a.shape[:2])
        try:
            fp, alp = orig(a)
        finally:
            frames.wheel_mask = wheel_mask
        s = wheel_solidity(a, wheel_mask(0.9), wheel_mask(1.12))
        f2 = fp * (1 - s[..., None]) + a * s[..., None]
        al2 = alp * (1 - s) + s
        al2[al2 < 0.02] = 0
        return f2, al2
    return matte


def finish_wheels(car, wheels, backdrop=(20, 23, 30), reach=(2.0, 4.5), blend=0.1, taper=(-0.85, -0.35)):
    """Finish a car that was cut out with art_matte (tyre outline = the art's), for the glowing road.
      - TOP front quarter of each wheel (the car faces right): tyre solid out to its oval, seam and wheel well
        closed. approved that look ("you got the top right quadrant right"). It fades out across hub level,
        because in the LOWER front the tyre's real edge is inside the oval: filling to the oval there made the dark
        rim painted over.
      - cast shadow: the art's own soft shadow stays behind the tyre and fades out between taper[0] and taper[1]
        tyre radii behind the centre line (the stretch marked in a paint-over: "feather some shading
        in"); none from there forward out to reach[0] radii; it returns slowly by reach[1], so the next wheel's back
        is as drawn."""
    a0 = _arr(car)
    h, w = a0.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(float)
    edged = solid_tyres(car, wheels, backdrop)
    edged, _ = close_tyre_seam(edged, wheels, backdrop)
    edged, _ = fill_wheel_wells(edged, wheels)
    w_top = np.zeros((h, w)); w_sh = np.zeros((h, w))
    for cx, cy, rx, ry in wheels:
        u = (xx - cx) / rx; v = (yy - cy) / ry
        r = np.hypot(u, v)
        above = np.clip((0.1 - v) / 0.2, 0, 1)                # 1 above hub level, 0 below, over 0.2 radii
        w_top = np.maximum(w_top, np.clip(u / blend, 0, 1) * above * np.clip((2.0 - r) / 0.5, 0, 1))
        t = np.clip((u - taper[0]) / (taper[1] - taper[0]), 0, 1)
        w_sh = np.maximum(w_sh, t * t * (3 - 2 * t) * np.clip((reach[1] - r) / (reach[1] - reach[0]), 0, 1))
    a1 = _mix(a0, _arr(edged), w_top)
    clear, _ = remove_ground_shadow(_img(a1), wheels)
    return _img(_mix(a1, _arr(clear), w_sh))


# ---------------------------------------------------------------------------------------------------------------
# The cut in front of each tyre, as a smooth curve (design note 2026-12-12: "create the cut lines like on this tire ...
# but with a much finer line like the black edge of this shadow? It looks too jagged otherwise").
# Where to cut comes from painted strokes (paint-overs): the inner edge of the painted arc, measured on both
# wheels, is about 0.92 tyre radii at 20-40 degrees below hub level, 0.94 at 40-50, 0.96 at 50-60, 0.98 at 60-70 and
# 1.00 at 70-80. Erasing whole screen pixels along the strokes gave the right place but a stair-stepped edge; cutting
# along this curve at the art's full size, with a soft edge, lets the down-scaling smooth it like the art's own edges.

_EDGE_POINTS = ((0, 1.0), (2, 1.0), (20, 0.925), (32, 0.92), (45, 0.94), (55, 0.96), (65, 0.98), (75, 1.0), (180, 1.0))


def _edge_table(step=0.25, window=4.0):
    x = np.arange(0, 180 + step, step)
    y = np.interp(x, [p[0] for p in _EDGE_POINTS], [p[1] for p in _EDGE_POINTS])
    n = int(round(window / step / 2)); pad = np.pad(y, n, mode='edge')
    return x, np.array([pad[i:i + 2 * n + 1].mean() for i in range(len(y))])     # rounds the corners of the curve


_EDGE_X, _EDGE_Y = _edge_table()


def tyre_edge(deg):
    """Where the tyre ends, in tyre radii, at `deg` degrees below hub level on the front side (0 = straight ahead,
    90 = straight down). 1.0 at hub level and from 75 degrees round to the back."""
    return np.interp(np.clip(deg, 0, 180), _EDGE_X, _EDGE_Y)


def _specks(solid, where, most=6):
    """Pixels of `solid` that form a group of at most `most` touching pixels (corners count) lying wholly inside
    `where`: leftovers floating free of the tyre and the body. -> boolean mask"""
    h, w = solid.shape; seen = np.zeros((h, w), bool); out = np.zeros((h, w), bool)
    for y, x in zip(*np.nonzero(solid & where)):
        if seen[y, x]: continue
        group = [(y, x)]; seen[y, x] = True; free = True; i = 0
        while i < len(group) and free:
            cy, cx = group[i]; i += 1
            for ny in range(max(cy - 1, 0), min(cy + 2, h)):
                for nx in range(max(cx - 1, 0), min(cx + 2, w)):
                    if not solid[ny, nx] or (ny, nx) in group: continue
                    if not where[ny, nx] or len(group) >= most: free = False; break
                    group.append((ny, nx)); seen[ny, nx] = True
                if not free: break
        if free:
            for gy, gx in group: out[gy, gx] = True
    return out


def smooth_front(car, wheels, backdrop=(20, 23, 30), soft_px=1.0, dark=35, limit=1.3, taper=(-0.85, -0.35), reach=(2.0, 4.5), ahead=None):
    """Below hub level, in front of each tyre (the car faces right; light comes from the front): the tyre ends at
    tyre_edge() with a soft edge `soft_px` wide each side, nothing dark is left outside it, and there is no cast
    shadow. Coloured, see-through car body next to the tyre is never touched.
    Under the tyre the cast shadow fades out between taper[0] and taper[1] radii behind the centre line (the stretch
    marked in a paint-over); further back everything is exactly as drawn. Ahead of the wheel the shadow
    stays away to reach[0] radii and returns slowly by reach[1], measured round the wheel. With `ahead` = (u0, u1)
    it is measured straight ahead of the wheel's centre line instead: none to u0 tyre radii ahead, as drawn from u1,
    so the shadow under the car starts at an upright soft edge and the bottom front of the tyre stays clear.
    Above hub level this step changes nothing."""
    a0 = _arr(car)
    h, w = a0.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(float)
    cut = a0.copy(); mean = a0[..., :3].mean(2); w_cut = np.zeros((h, w)); w_sh = np.zeros((h, w))
    for cx, cy, rx, ry in wheels:
        u, v = (xx - cx) / rx, (yy - cy) / ry
        r = np.hypot(u, v); ang = np.degrees(np.arctan2(v, u))
        edge = tyre_edge(ang); hw = soft_px / min(rx, ry)
        t = np.clip((edge + hw - r) / (2 * hw), 0, 1); keep = t * t * (3 - 2 * t)
        under = (v > 0.7) & (np.abs(u) < 0.9)                 # straight under the tyre there is only ground
        zone = (v > 0) & (r <= limit) & (r > edge - hw) & (cut[..., 3] > 0) & ((mean < dark) | under)
        cut[..., 3] = np.where(zone, cut[..., 3] * keep, cut[..., 3])
        # a ring pixel a shade brighter than `dark` survives the line above as a dot floating ahead of the tyre
        ring = (v > 0) & (r <= limit) & (r > edge + hw)
        cut[..., 3] = np.where(_specks((cut[..., 3] > 0) & (mean > SHADOW), ring), 0, cut[..., 3])
        s = np.clip((u - taper[0]) / (taper[1] - taper[0]), 0, 1); side = s * s * (3 - 2 * s)
        here = side * np.clip(v / 0.14, 0, 1)
        # the tyre cut is complete wherever it applies; how far the SHADOW stays away is a separate matter (reach).
        # One weight for both let the solid floor ring come back whenever the shadow was brought back near the tyre.
        w_cut = np.maximum(w_cut, here)
        far = (reach[1] - r) / (reach[1] - reach[0]) if ahead is None else (ahead[1] - u) / (ahead[1] - ahead[0])
        w_sh = np.maximum(w_sh, here * np.clip(far, 0, 1))
    clear, _ = remove_ground_shadow(_img(cut), wheels)
    away = np.where(w_cut > 0, w_sh / np.maximum(w_cut, 1e-9), 0)             # the reach part alone, 0..1
    return _img(_mix(a0, _mix(cut, _arr(clear), away), w_cut))


def top_front(car, wheels, backdrop=(20, 23, 30), blend=0.1):
    """The look approved for the TOP front quarter of each wheel ("you got the top right quadrant right"): tyre
    solid out to its oval, the seam beside it closed, the wheel-well sliver closed. It comes in across the wheel's
    centre line (`blend` radii) and goes out across hub level (0.2 radii); below hub level and behind the wheel
    nothing changes."""
    a0 = _arr(car)
    h, w = a0.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(float)
    edged = solid_tyres(car, wheels, backdrop)
    edged, _ = close_tyre_seam(edged, wheels, backdrop)
    edged, _ = fill_wheel_wells(edged, wheels)
    wt = np.zeros((h, w))
    for cx, cy, rx, ry in wheels:
        u, v = (xx - cx) / rx, (yy - cy) / ry
        wt = np.maximum(wt, np.clip(u / blend, 0, 1) * np.clip((0.1 - v) / 0.2, 0, 1) * np.clip((2.0 - np.hypot(u, v)) / 0.5, 0, 1))
    return _img(_mix(a0, _arr(edged), wt))


# ---------------------------------------------------------------------------------------------------------------
# "the shadowing needs to reach to the back tire" (design note 2026-12-12, with a mock-up painted over preview_v12 B).
# In the art the cast shadow under the sill never reached the tyre: its last 0.1-0.3 tyre radii were the solid floor
# ring (upstream frames.py:69), which the cut in front of the tyre removes. The mock-up fills that gap with the band
# itself, straight to the tyre, and leaves the bottom front of the tyre clear. Measured on the screenshot: the fill
# runs x 191-224, y 176-201 in the 450x255 picture (0.6-1.55 tyre radii ahead of the rear wheel's centre line).

def _moved(a, dx, dy):
    """a(x + dx, y + dy) for a whole number dx and any dy (rows blended); 0 where that falls off the picture."""
    h, w = a.shape; col = np.zeros((h, w))
    if dx >= 0: col[:, :w - dx] = a[:, dx:]
    else: col[:, -dx:] = a[:, :w + dx]
    def rows(k):
        o = np.zeros((h, w))
        if k >= 0: o[:h - k] = col[k:]
        else: o[-k:] = col[:h + k]
        return o
    k = int(np.floor(dy)); f = dy - k
    return rows(k) if f == 0 else rows(k) * (1 - f) + rows(k + 1) * f


def shadow_to_tyre(car, drawn, wheels, slope=0.0, shift=1.0, start=(0.35, 0.55), end=(1.5, 1.9), soft_px=1.0, lift=3):
    """Continue the cast shadow under the car back to the front of each tyre.
    `car` is the picture after smooth_front (ring cut, shadow in front removed); `drawn` is the same picture before
    it, where the shadow is taken from. The stretch of band `shift` tyre radii further ahead is copied back along the
    band's own direction (`slope`, y per x), so the copy keeps the band's grain and its soft lower edge runs straight
    on to the tyre. Nothing is copied to below the band: the bottom front of the tyre stays clear.
    Only the ground and the tyre's own soft edge take the copy (the see-through body is never darkened); where the
    shadow as drawn is already there, the darker of the two stands, so nothing gets darker than the art. The copy
    comes in from start[0]..start[1] radii ahead of the wheel's centre line and hands over to the art by
    end[0]..end[1]. Above hub level and behind the centre line nothing changes. `lift`: rows the band's top value is
    carried up under the body, so a copy that lands a hair high leaves no bright sliver under the sill."""
    a = _arr(car); h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(float)
    bare, _ = remove_ground_shadow(drawn, wheels)
    G = _arr(drawn)[..., 3] - _arr(bare)[..., 3]              # cast shadow on the ground as drawn, 0..255
    up = G.copy()
    for k in range(1, lift + 1): up[:-k] = np.maximum(up[:-k], G[k:])
    G = np.where(G > 0, G, up)
    rows = np.arange(h)[:, None]
    for cx, cy, rx, ry in wheels:
        al = a[..., 3] / 255.0; mean = a[..., :3].mean(2)
        part = (mean > SHADOW) & (al > 0.3)
        ground = rows > np.where(part.any(0), (part * rows).max(0), -1)[None, :]
        u, v = (xx - cx) / rx, (yy - cy) / ry; r = np.hypot(u, v)
        D = int(round(shift * rx))
        ext = (np.clip((u - start[0]) / (start[1] - start[0]), 0, 1) * np.clip(v / 0.14, 0, 1)
               * np.clip((end[1] - u) / (end[1] - end[0]), 0, 1))
        t = _moved(G, D, slope * D) / 255.0 * ext
        m = min(rx, ry); rim = np.abs(r - tyre_edge(np.degrees(np.arctan2(v, u)))) <= (soft_px + 0.5) / m
        where = (ground | rim) & (t > 0)
        dark = (mean <= SHADOW) | (al == 0)                    # shadow or nothing here: the darker of the two stands
        over = al + t * (1 - al)                               # a coloured soft pixel: the shadow goes under it
        rgb = np.where((dark & (t > al))[..., None], 0.0, a[..., :3])
        rgb = np.where(dark[..., None], rgb, a[..., :3] * (al / np.maximum(over, 1e-6))[..., None])
        a[..., :3] = np.where(where[..., None], rgb, a[..., :3])
        a[..., 3] = np.where(where, np.where(dark, np.maximum(al, t), over) * 255.0, a[..., 3])
    return _img(a)


# ---------------------------------------------------------------------------------------------------------------
# "can you add two very light lines so that the tires don't look like the whole car is floating on the blue?"
# (design note 2026-12-12: a paint-over on v13.) Measured on the picture, in the
# 450x255 body picture: rear x 144.0-171.6, y 208.9 -> 206.6, strongest darkening 17 %; front x 367.8-391.8,
# y 167.8 -> 165.2, 30 %; both about 2 px across. In wheel terms each runs on the ground from about 0.72 tyre radii
# behind the wheel's centre line to just ahead of it, passing the tyre's lowest point.

def ground_line(car, p0, p1, opacity=0.2, width=2.0, fade=3.0):
    """A soft dark stroke on the ground from p0 to p1 (x, y), black at `opacity` along its middle. `width` is where
    it has fallen to half strength across; the ends fade in over `fade` px. It goes UNDER what is drawn: a solid
    pixel is untouched, a soft-edged one keeps its own colour and gets the stroke behind it, shadow gets darker."""
    a = _arr(car); h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(float)
    (x0, y0), (x1, y1) = p0, p1; n = float(np.hypot(x1 - x0, y1 - y0)); ux, uy = (x1 - x0) / n, (y1 - y0) / n
    s = (xx - x0) * ux + (yy - y0) * uy                       # along the stroke
    d = (yy - y0) * ux - (xx - x0) * uy                       # across it
    t = np.clip(np.minimum(s, n - s) / fade, 0, 1)
    k = opacity * np.exp(-0.5 * (d / (width / 2.3548)) ** 2) * t * t * (3 - 2 * t)
    k[k < 0.004] = 0
    al = a[..., 3] / 255.0; new = al + k * (1 - al)
    a[..., :3] = np.where((k > 0)[..., None], a[..., :3] * (al / np.maximum(new, 1e-6))[..., None], a[..., :3])
    a[..., 3] = np.where(k > 0, new * 255.0, a[..., 3])
    return _img(a)
