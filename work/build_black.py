#!/usr/bin/env python3
"""Black-car variant of COPO-Greg/ev6-gt-home-graphic v1.3.0 frames.

Reuses upstream art/frames.py unchanged except recolor(). The Range box is taken from the
released v1.3.0 frames: an unboxed rebuild of the ORIGINAL colours is diffed against the
released frame, and wherever they differ (the box and its shadow) the released pixel is kept.
EV6_OWNART=1 (2.0.0, the public package): no stock pixels. The upstream Range box is a crop of the stock launcher
frames and its charging bolt is the stock bolt (upstream art/frames.py, art/build_frames.py), so both are drawn
from scratch instead (work/own_art.py), on the night and the day frames.

usage: python -P build_black.py preview|all [variant]
"""
import os, sys
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
UP = os.path.join(ROOT, 'upstream')
REL = os.path.join(ROOT, 'upstream-release', 'pkg', 'files')
OUT = os.path.join(ROOT, os.environ.get('EV6_OUT', 'out'))   # build output; the green package builds to out-green
BLANK = os.path.join(ROOT, 'work', 'blank-stock') + '/'

sys.path.insert(0, UP)
import frames as F  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import own_art as OA  # noqa: E402

F.HERE = UP
F.STOCK = BLANK
_orig_recolor = F.recolor

# Black body. lo = darkest paint, hi = brightest highlight / panel line; ak = alpha gain on the shell.
VARIANTS = {
    'black':  {'night': ((14, 15, 18), (190, 196, 204), 1.45), 'day': ((10, 11, 13), (150, 155, 162), 1.9)},
}
VAR = 'black'
CUR = {'col': 'c'}
OUTLINE = {'y': (255, 172, 40), 'r': (240, 52, 40)}   # night outline colour per warning level
# Look by charge level, whatever set (c / y_ / r_) the launcher draws from. Frame i = (20-i)*5 % (upstream frames.py).
# design note 2026-12-11: yellow from 20 %, red from 10 %, outline stronger as charge drops, red ground glow at 5 % and 0 %.
LEVEL = {16: ('y', 0.55), 17: ('y', 0.80), 18: ('r', 0.75), 19: ('r', 0.88), 20: ('r', 1.0)}   # i -> (look, strength)
DIMSETS = {   # i -> brightness of paint / glass / wheels (1 = no dimming)
    'soft':   {16: 0.94, 17: 0.88, 18: 0.80, 19: 0.72, 20: 0.64},
    'strong': {16: 0.88, 17: 0.76, 18: 0.62, 19: 0.50, 20: 0.38},
}
DIMSET = os.environ.get('EV6_DIMSET', 'soft')
OWNART = os.environ.get('EV6_OWNART', '1') == '1'   # on by default in this repo (the 1.x path uses stock pixels)   # 2.0.0: drawn Range box and bolt, no stock pixels
BOX_COL = (slice(196, None), slice(577, None))       # the Range box column (upstream: nothing else may reach it)
GLOW_FROM = 19                    # frames 19 (5 %) and 20 (0 %) get the red ground glow


def ground_glow(strength):
    """Soft red glow on the ground under the car (drawn beneath the car layer)."""
    IF = __import__('PIL.ImageFilter', fromlist=['x'])
    ss = 2
    m = Image.new('L', (F.W * ss, F.H * ss), 0)
    # car footprint on the ground (frame px): near-rear, near-front, far-front, far-rear contact area, padded
    foot = [(232, 268), (575, 208), (446, 176), (112, 240)]   # near side + driver's side under the car
    dr = __import__('PIL.ImageDraw', fromlist=['x']).Draw(m)
    dr.polygon([(x * ss, y * ss) for x, y in foot], fill=255)
    # driver's-side spill: a band along the far rocker so the glow shows left of the near rear wheel
    dr.line([(x * ss, y * ss) for x, y in ((70, 256), (200, 242), (300, 222), (446, 190))], fill=255, width=22 * ss)
    dr.ellipse([(80 * ss, 236 * ss), (220 * ss, 266 * ss)], fill=255)   # pool under the driver's-side rear tyre
    m = m.resize((F.W, F.H), Image.LANCZOS).filter(IF.GaussianBlur(16))
    a = np.array(m).astype(float) / 255
    xx = np.arange(F.W)[None, :]
    a *= np.clip((590 - xx) / 20, 0, 1)            # stay clear of the Range box column
    layer = np.zeros((F.H, F.W, 4)); layer[..., :3] = (255, 36, 24); layer[..., 3] = np.clip(a * strength, 0, 1) * 255
    return Image.fromarray(layer.round().astype(np.uint8), 'RGBA')


# Far-side (driver's side) rear tyre, missing from the source art (design note 2026-12-11).
# Placed from the slab geometry: across-car shift ~(-59,-12) px/m, track ~1.6 m (estimate) ->
# ground contact ~(155,237); same ellipse shape as the near rear wheel, ~12 % smaller.
# v2 (design note: v1 at (150,203) "definitely not in the right place"): placed from the rear light bar, which spans the
# tailgate width: near end ~(215,145) -> far end ~(36,92) = (-179,-53) for ~1.88 m body width (estimate) ->
# ~(-155,-46) per 1.63 m track (estimate). Near rear contact (251,257) -> far contact ~(96,211); ~15 % smaller.
FAR_TYRE = tuple(float(v) for v in os.environ.get('EV6_FARTYRE', '98,168,39,44').split(','))


def far_tyre(dim=1.0):
    ss = 4
    cx, cy, rx, ry = FAR_TYRE
    yy, xx = np.mgrid[0:F.H * ss, 0:F.W * ss] / ss
    r = np.hypot((xx - cx) / rx, (yy - cy) / ry)               # 1.0 = outer edge of the tyre
    inside = np.clip((1.0 - r) * rx * 1.5, 0, 1)                # anti-aliased outer edge
    # tread band (0.78-1.0) a little lighter, inner face (rim back / brake) darker, faint inner ring
    # plain dark rubber; only the lower tread edge catches a little light (no rings to show through the body)
    low = np.clip(((yy - cy) / ry - 0.55) / 0.3, 0, 1)
    col = 13 + 12 * (r > 0.8) + 45 * low * np.exp(-((r - 0.95) / 0.05) ** 2)
    # light falls from above-right (upstream art): darken the lower-left of the tyre a bit
    shade = np.clip(1 - 0.25 * ((xx - cx) / rx * -0.5 + (yy - cy) / ry * 0.8), 0.6, 1.1)
    c = np.clip(col * shade * dim, 0, 255)
    layer = np.zeros((F.H * ss, F.W * ss, 4))
    layer[..., 0] = c; layer[..., 1] = c * 1.02; layer[..., 2] = c * 1.08; layer[..., 3] = inside * 255
    return Image.fromarray(layer.round().clip(0, 255).astype(np.uint8), 'RGBA').resize((F.W, F.H), Image.LANCZOS)


# Wheel clean-up from the EV-screen body picture (1.1.1), on the night widget frames. design note 2026-12-12: "all of them
# probably need it. It's just that it shows up more when there is glow underneath it (like the red)."
# Same steps and numbers as build_evmain.py (top_front -> smooth_front -> shadow_to_tyre -> two ground lines).
# Approved from trial 2 (design note 2026-12-12: "trial 2 looks perfect"). It runs only inside build() (the widget frames);
# build_evmain.py and the preview scripts call F.car_layer themselves and keep getting the car as drawn.
# EV6_WIDGET_WHEELS=0 switches it off (gives the 1.0.0 frames again).
WHEEL_FIX = os.environ.get('EV6_WIDGET_WHEELS', '1') == '1'
# 2.0.0 day frames: around each near wheel the reference (night, fixed) pixels are used. Above the axle line: the whole
# inner fender well, from the tyre out to where it meets the body, i.e. up to (not including) the art's own fender
# outline (design note 2026-12-14: "copy over the entire inner fender well, up to the point where it meets the body"), found
# on each ray as the first bright ridge of the reference car as it looks at night (as own_art.fender_outline does for
# the EV screen). Below it: the tyre's lower half, cast shadow and ground line (oval BOTTOM_X x BOTTOM_Y). (Try 1, a
# plain oval x1.10 on top, reached past the outline and brought the black car's body along: a gray-blue halo.)
DAY_WHEEL_REGION = {'tyre': 1.02, 'bottom_x': 1.18, 'bottom_y': 1.28, 'ground_from': 0.70, 'line_lum': 44,
                    'liner_lum': 20, 'search': (0.98, 1.40), 'default': 1.06,
                    'rear_low': {'deg': 70.0, 'ramp_deg': (0.0, 12.0, 18.0, 70.0), 'ramp_r': (1.10, 1.10, 1.17, 1.17),
                                 'well_to': 15.0}}
_REGION = {}
# A paint-over of the rear wheel (2026-12-14), measured in tyre radii by angle
# (0 = towards the front, negative = up): GREEN "needs to be dark, because it's the inside fender well" = the outer
# edge of the stroke; RED "needs to be light, because it's part of the car's outside fender" = the stroke's outer
# edge, from RED_IN (the fender laps over the tyre's back edge).
REAR_PAINT = {'green': ((-45.0, 1.03), (-35.0, 1.161), (-25.0, 1.137), (-15.0, 1.096), (-5.0, 1.076), (5.0, 1.062)),
              'red': ((-200.0, 1.173), (-190.0, 1.121), (-180.0, 1.062), (-170.0, 1.036), (-160.0, 1.041),
                      (-150.0, 1.022), (-140.0, 1.042), (-130.0, 1.043), (-120.0, 1.043)),
              'red_in': 0.93}


def _fender_line(night_lum, cx, cy, rx, ry, degs):
    """Per angle (0 = towards the front, negative = up), the radius in tyre radii of the first bright ridge."""
    H, W = night_lum.shape; R = DAY_WHEEL_REGION; out = []
    for dg in degs:
        t = np.radians(dg); rr = np.arange(R['search'][0], R['search'][1], 0.005); vals = []
        for r in rr:
            x, y = cx + r * rx * np.cos(t), cy + r * ry * np.sin(t)
            xi, yi = int(np.floor(x - 0.5)), int(np.floor(y - 0.5))
            if not (0 <= xi < W - 1 and 0 <= yi < H - 1):
                break
            fx, fy = x - 0.5 - xi, y - 0.5 - yi; v = night_lum[yi:yi + 2, xi:xi + 2]
            vals.append(v[0, 0] * (1 - fx) * (1 - fy) + v[0, 1] * fx * (1 - fy) + v[1, 0] * (1 - fx) * fy + v[1, 1] * fx * fy)
        vals = np.array(vals); rr = rr[:len(vals)]
        ridge = [k for k in range(1, len(vals) - 1) if vals[k] >= R['line_lum'] and vals[k] >= vals[k - 1] and vals[k] >= vals[k + 1]]
        # the outline is the first bright ridge AFTER the dark liner band outside the tyre (the tyre's own edge can be
        # a bright ridge too, before the liner); where there is no liner (tyre meets body), the first ridge
        dark = [k for k in range(len(vals) - 1) if rr[k] >= 1.0 and vals[k] < R['liner_lum'] and vals[k + 1] < R['liner_lum']]
        if dark:
            after = [k for k in ridge if k > dark[0]]
            hit = rr[after[0]] if after else None
        else:
            hit = rr[ridge[0]] if ridge else None
        out.append(hit if hit is not None else np.nan)
    o = np.array(out, float)
    o = np.where(np.isnan(o), R['default'], o)
    pad = 3; op = np.concatenate([o[:1].repeat(pad), o, o[-1:].repeat(pad)])
    return np.array([np.median(op[k:k + 2 * pad + 1]) for k in range(len(o))])


def _day_wheel_region(shape):
    if 'm' not in _REGION:
        from PIL import ImageDraw, ImageFilter
        H, W = shape; ss = 4; R = DAY_WHEEL_REGION
        a1 = _plain_fix('night', 'upstream-night')[1]; al = a1[..., 3:4] / 255
        lum = (a1[..., :3] * al + np.array([10.0, 10.0, 12.0]) * (1 - al)) @ np.array([0.299, 0.587, 0.114])
        m = Image.new('L', (W * ss, H * ss), 0); d = ImageDraw.Draw(m); lines = []
        for cx, cy, rx, ry in WHEELS_W:
            degs = np.arange(-180.0, 0.01, 0.5); rl = _fender_line(lum, cx, cy, rx, ry, degs) - 0.02
            if not lines:                                       # rear wheel: the GREEN marks (inner well, dark)
                g_d, g_r = np.array(REAR_PAINT['green']).T
                rl = np.maximum(rl, np.interp(degs, g_d, g_r, left=0, right=0))
            lines.append((round(float(rl.min()), 3), round(float(rl.max()), 3)))
            top = [((cx + r * rx * np.cos(np.radians(g))) * ss, (cy + r * ry * np.sin(np.radians(g))) * ss) for r, g in zip(rl, degs)]
            d.polygon([(cx * ss, cy * ss)] + top, fill=255)
            if not lines[1:]:                                   # WHEELS_W[0] = the rear wheel
                # its door side below the axle line too (design note 2026-12-14: body colour "intruding slightly into the
                # interior fender well" there, and a light line in the shadow below it = a gap between this area and
                # the under-car shadow): the art has no outline ridge below the axle, so at least REAR_LOW['r'] tyre
                # radii (REAR_LOW ramp), from 0 down to REAR_LOW['deg'] degrees; down to REAR_LOW['well_to'] it is well (night look)
                RL = DAY_WHEEL_REGION['rear_low']
                dl = np.arange(0.0, RL['deg'] + 0.01, 0.5)
                rmin = np.interp(dl, RL['ramp_deg'], RL['ramp_r'])     # 1.10 near the axle (the body starts there), 1.17 lower
                rlow = np.maximum(_fender_line(lum, cx, cy, rx, ry, dl) - 0.02, rmin)
                low_pts = [((cx + r * rx * np.cos(np.radians(g))) * ss, (cy + r * ry * np.sin(np.radians(g))) * ss) for r, g in zip(rlow, dl)]
                d.polygon([(cx * ss, cy * ss)] + low_pts, fill=255)
                w = Image.new('L', m.size, 0); dw = ImageDraw.Draw(w)
                dw.polygon([(cx * ss, cy * ss)] + top, fill=255)
                dw.polygon([(cx * ss, cy * ss)] + [pt for pt, g in zip(low_pts, dl) if g <= RL['well_to']], fill=255)
                _REGION['rear_well'] = np.array(w.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))).astype(float) / 255
                # the RED marks: the outside fender lapping over the tyre's back edge stays the day car's (light)
                e_d, e_r = np.array(REAR_PAINT['red']).T
                ed = np.arange(e_d[0], e_d[-1] + 0.01, 0.5); er = np.interp(ed, e_d, e_r) + 0.01
                outer = [((cx + r * rx * np.cos(np.radians(g))) * ss, (cy + r * ry * np.sin(np.radians(g))) * ss) for r, g in zip(er, ed)]
                inner = [((cx + REAR_PAINT['red_in'] * rx * np.cos(np.radians(g))) * ss, (cy + REAR_PAINT['red_in'] * ry * np.sin(np.radians(g))) * ss) for g in ed[::-1]]
                ex = Image.new('L', m.size, 0); ImageDraw.Draw(ex).polygon(outer + inner, fill=255)
                _REGION['rear_keep'] = np.array(ex.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))).astype(float) / 255
            # below the axle line: the tyre's lower half, plus the ground strip under it (cast shadow, ground line);
            # not the sides at axle height, where the reference has the black car's bumper and sill (gray-blue patches)
            t = R['tyre']
            d.pieslice([(cx - rx * t) * ss, (cy - ry * t) * ss, (cx + rx * t) * ss, (cy + ry * t) * ss], 0, 180, fill=255)
            bx, by = R['bottom_x'], R['bottom_y']
            g = Image.new('L', m.size, 0); dg = ImageDraw.Draw(g)
            dg.pieslice([(cx - rx * bx) * ss, (cy - ry * by) * ss, (cx + rx * bx) * ss, (cy + ry * by) * ss], 0, 180, fill=255)
            dg.rectangle([0, 0, m.size[0], (cy + ry * R['ground_from']) * ss], fill=0)
            m.paste(255, mask=g)
        m = m.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
        mm = np.array(m).astype(float) / 255
        # the shadow under the car, as dark as the reference's (design note 2026-12-14: "even though the car itself might now
        # be 'light', ... the SHADOW under the car is still appropriate"; upstream's day colours fade it to 55 %):
        # everything below the lowest edge of the car's shell in each column comes from the reference too
        Fb, alb = F._cache['base']
        shell = (Fb.mean(2) > 6) & (alb > 0.15) & (F.wheel_mask(1.1) < 0.5)
        low = np.full(W, -1, int)
        for x in range(W):
            ys = np.nonzero(shell[:, x])[0]
            if len(ys): low[x] = ys.max()
        k = 3; lp = np.concatenate([low[:1].repeat(k), low, low[-1:].repeat(k)])
        low = np.array([int(np.median(lp[i:i + 2 * k + 1])) for i in range(W)])
        under = np.zeros((H, W)); yy = np.arange(H)[:, None]
        under[(yy > low[None, :] + 1) & (low[None, :] >= 0)] = 1.0
        under = np.array(Image.fromarray((under * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))).astype(float) / 255
        keep = _REGION['rear_keep']
        _REGION['m'] = np.maximum(mm, under) * (1 - keep)
        _REGION['rear_well'] = _REGION['rear_well'] * (1 - keep)
        print(f'day wheel region: fender outline (tyre radii) rear {lines[0]}, front {lines[1]}', flush=True)
    return _REGION['m']
_IN_WIDGET = [False]
WIDGET_LINES = os.environ.get('EV6_WIDGET_LINES', '1') == '1'
WHEELS_W = [(*F.P(wx, wy), rx * F.K * F.S, ry * F.K * F.S) for wx, wy, rx, ry in F.WHEELS]
SHADOW_SLOPE = -0.16
GROUND_LINES = ((-0.78, 0.047, 0.10, -0.021, 0.18), (-0.765, 0.058, 0.19, -0.029, 0.32))      # rear, front
_orig_car_layer = F.car_layer


def fix_wheels(car):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import evart
    gb = tuple(float(v) for v in F.GB)
    body = evart.top_front(car, WHEELS_W, backdrop=gb)
    body = evart.shadow_to_tyre(evart.smooth_front(body, WHEELS_W, backdrop=gb, ahead=(1.0, 1.3)), body, WHEELS_W,
                                slope=SHADOW_SLOPE)
    if WIDGET_LINES:
        for (cx, cy, rx, ry), (u0, d0, u1, d1, op) in zip(WHEELS_W, GROUND_LINES):
            body = evart.ground_line(body, (cx + u0 * rx, cy + (1 + d0) * ry), (cx + u1 * rx, cy + (1 + d1) * ry),
                                     opacity=op, width=2.5, fade=4.0)
    return body


_PLAIN = {}


def _plain_fix(mode='night', source=None):
    """(plain car, plain car with the wheel fix) as float RGBA arrays. The plain car = the night black car with no
    warning look and no dimming, the same car the EV screen starts from. The fix is worked out on it ONCE, because
    evart tells tyre from shadow by brightness and the dimmed frames would be cut differently (trial 1, 2026-12-12:
    up to 312 px differed at 0 %), which would make the tyre edges jump between charge levels."""
    # Day frames (2.0.1). Design note 2026-12-14 on the 2.0.0 day widget: "the tires front and rear are messed up - there
    # is shadowing in front of the tires, and in back of the tires there is tread missing"; the EV screen day tyres are
    # the reference ("correct"). Working the fix out on the day car itself misread the light car, so the day frames
    # copy from a night car instead (car_layer_fixed, _day_wheel_region).
    # source='upstream-night' (2.0.0/2.0.1 day frames): the night car in upstream's OWN night colours with the fix. That
    # is the copy source approved for the day widget ("close enough. Ship it all."); the exact black car (B) gave
    # dark hooks beside the arches (compared 2026-12-14, day-approved-vs-corrected.png). Night frames: the black car.
    key = (mode, source)
    if key not in _PLAIN:
        keep = dict(CUR); saved = F._cache.pop((mode, False), None); rc = F.recolor
        CUR.clear(); CUR.update({'col': 'c', 'k': 1.0, 'dim': 1.0})
        # the colours must be the mode's own whatever ran before: the day frames are built first, with upstream's
        # colours active, and computing the night reference under those gave the wrong base (2.0.1 build, 2026-12-14:
        # 63 night frames changed against 2.0.0; caught by comparing hashes before shipping)
        F.recolor = _orig_recolor if (mode == 'day' or source == 'upstream-night') else recolor_black
        c0 = _orig_car_layer(mode, False)
        F.recolor = rc
        F._cache.pop((mode, False), None)
        if saved is not None:
            F._cache[(mode, False)] = saved
        CUR.clear(); CUR.update(keep)
        _PLAIN[key] = (np.array(c0).astype(float), np.array(fix_wheels(c0)).astype(float))
    return _PLAIN[key]


def car_layer_fixed(mode, warm):
    car = _orig_car_layer(mode, warm)
    night_ok = mode == 'night' and F.recolor is recolor_black
    day_ok = OWNART and mode == 'day' and F.recolor is _orig_recolor
    if not (WHEEL_FIX and _IN_WIDGET[0]) or not (night_ok or day_ok):
        return car
    key = ('wheels', mode, warm)
    if key not in F._cache:
        # apply the plain car's change to this frame's car, in premultiplied colour: where the fix cut a pixel back
        # (alpha down by s), this frame's pixel is cut back by the same share; whatever the fix added (tyre fill,
        # shadow, ground lines) is added on top. A frame equal to the plain car gets exactly the fixed plain car.
        a0, a1 = _plain_fix('night', 'upstream-night' if mode == 'day' else None); af = np.array(car).astype(float)
        al0, al1, alf = a0[..., 3] / 255, a1[..., 3] / 255, af[..., 3] / 255
        s = np.where(al0 > 0, np.clip(al1 / np.maximum(al0, 1e-9), 0, 1), 1.0)
        P0, P1, Pf = (x[..., :3] * y[..., None] for x, y in ((a0, al0), (a1, al1), (af, alf)))
        if mode == 'day':
            # day (2.0.0): design note 2026-12-14: the EV-screen day tyres are "correct", "Can't you just use the reference
            # set?" They are the night plain car with the approved fix (a1), so the day frame takes a1's pixels around
            # each near wheel (tyre, rim, the liner above it, the cast shadow and ground line under it; DAY_WHEEL_REGION,
            # feathered), and keeps its own light body elsewhere, with only the fix's cuts (the solid floor ring goes).
            M = _day_wheel_region(al0.shape); Wr = _REGION['rear_well']
            # the rear well as at night (opaque over the night background), as on the EV screen (own_art.rear_well):
            # there the reference is dark; its see-through well pixels would turn gray on the light day background
            al1n = al1 + (1 - al1) * Wr
            P1n = P1 + np.array([10.0, 10.0, 12.0]) * ((1 - al1) * Wr)[..., None]
            alc = alf * s; Pc = Pf * s[..., None]
            alr = np.clip(al1n * M + alc * (1 - M), 0, 1)
            Pr = np.clip(P1n * M[..., None] + Pc * (1 - M[..., None]), 0, None)
        else:
            alr = np.clip(alf * s + (al1 - al0 * s), 0, 1)
            Pr = np.clip(Pf * s[..., None] + (P1 - P0 * s[..., None]), 0, None)
        rgb = np.where(alr[..., None] > 0, Pr / np.maximum(alr, 1e-9)[..., None], af[..., :3])
        F._cache[key] = Image.fromarray(np.dstack([rgb, alr * 255]).round().clip(0, 255).astype(np.uint8), 'RGBA')
    return F._cache[key]


F.car_layer = car_layer_fixed    # frames.frame() looks car_layer up in its own module, so it gets this one


STRIP = (28, 126, 202, 162)     # lower tailgate chrome strip box (frame px)
STRIP_T = 0.40                    # brightness (t) above which a pixel in that box is the strip
AMBER = np.array((255, 160, 24), float)
# lamp boxes in frame pixels (x0, y0, x1, y1), measured on the 798x318 night frame
CHEVRON = (130, 108, 224, 154)    # dotted rear-lamp section -> hazard
BUMPER = (114, 184, 170, 200)     # lower rear lamp -> hazard
LIGHTBAR = (28, 86, 134, 118)     # solid rear light bar -> brighter brake light at red
DRL = (556, 86, 594, 108)         # front DRL sliver -> hazard


# Caliper colour, one package each (EV6_CALIPER). purple: "make the green disc calipers purple" (1.0.0).
# green (1.2.0; design note 2026-12-12: "whatever the proper color is for an EV6 GT caliper", picked option E): Kia names
# no paint code, only "neon green". Measured on Kia's own GT picture (kia.com .../kia-ev6-pe-grade-comparison-gt.webp):
# hue about 80 deg, brightest tenth of the caliper pixels ~ (151,197,50). calipers() multiplies the target by G/140
# (the art's mid-tones sit near G 116), so the target is set to put the mid-tones on that colour.
CALIPER_COLOURS = {'purple': (150, 70, 235), 'green': (182, 237, 60)}
CALIPER = os.environ.get('EV6_CALIPER', 'purple')
CALIPER_RGB = np.array(CALIPER_COLOURS[CALIPER], float)

# Charging bolt: near-white, it got lost on the light grey slab. 1 px line round the solid bolt, drawn over its soft
# glow and under the bolt (design note 2026-12-12: "outline green e is subtle enough"), on both packages.
BOLT_OUTLINE = (182, 237, 60)


def outline_bolt(img, rgb=BOLT_OUTLINE, px=1):
    a = np.array(img.convert('RGBA')).astype(float)
    core = Image.fromarray(((a[..., 3] > 200) * 255).astype(np.uint8))
    IF = __import__('PIL.ImageFilter', fromlist=['x'])
    ring = np.clip(np.array(core.filter(IF.MaxFilter(2 * px + 1))).astype(float) / 255 - np.array(core).astype(float) / 255, 0, 1)
    a[..., :3] = a[..., :3] * (1 - ring[..., None]) + np.array(rgb, float) * ring[..., None]
    a[..., 3] = np.maximum(a[..., 3], ring * 255)
    return Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA')


def calipers(img):
    """Green brake calipers -> this package's caliper colour (CALIPER_RGB), only inside the two wheel ellipses; keeps
    shading."""
    a = np.array(img).astype(float)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    # calipers are a dull lime, ~ (90,116,34): green leads red by ~26 and blue by ~80
    green = (np.clip((G - R - 8) / 16, 0, 1) * np.clip((G - B - 25) / 25, 0, 1)
             * (a[..., 3] > 0) * (F.wheel_mask(1.0) > 0.3))
    k = np.clip(G / 140, 0, 1.3)[..., None]
    a[..., :3] = a[..., :3] * (1 - green[..., None]) + np.clip(CALIPER_RGB * k, 0, 255) * green[..., None]
    return Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA'), int((green > 0.5).sum())


def _glow(mask, rgb, radius, strength):
    IF = __import__('PIL.ImageFilter', fromlist=['x'])
    g = np.array(Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8)).filter(IF.GaussianBlur(radius))).astype(float) / 255
    layer = np.zeros(mask.shape + (4,)); layer[..., :3] = rgb; layer[..., 3] = np.clip(g * strength, 0, 1) * 255
    return Image.fromarray(layer.round().astype(np.uint8), 'RGBA')


_LAMP = {}


def lamps(img, col):
    """Night yellow/red: amber hazards (rear chevron, bumper lamp, front DRL); red adds brighter brake lights."""
    # find lamp pixels on the plain black car (no warning outline), so tinted body lines never count as lamps
    if 'lampsrc' not in _LAMP:
        F._cache.clear(); keep = CUR['col']; CUR['col'] = 'c'
        _LAMP['lampsrc'] = np.array(F.car_layer('night', False)).astype(float)
        F._cache.clear(); CUR['col'] = keep
    s = _LAMP['lampsrc']
    R, G, B, A = s[..., 0], s[..., 1], s[..., 2], s[..., 3] / 255
    a = np.array(img).astype(float)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    inbox = lambda b: (xx >= b[0]) & (xx < b[2]) & (yy >= b[1]) & (yy < b[3])
    red = np.clip((R - np.maximum(G, B) * 1.6 - 30) / 60, 0, 1) * (A > 0.25)
    haz = red * (inbox(CHEVRON) | inbox(BUMPER))
    lum = s[..., :3].mean(2)
    drl =np.clip((lum - 110) / 60, 0, 1) * (A > 0.25) * inbox(DRL)
    hm = np.maximum(haz, drl)
    k = np.clip(np.maximum(R, lum) / 255, 0.45, 1) ** 0.6
    a[..., :3] = a[..., :3] * (1 - hm[..., None]) + (AMBER * k[..., None]) * hm[..., None]
    out = Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA')
    glow = Image.new('RGBA', out.size, (0, 0, 0, 0))
    glow.alpha_composite(_glow(hm, AMBER, 5, 0.9))
    if col == 'r':
        brake = red * inbox(LIGHTBAR)
        a2 = np.array(out).astype(float)
        a2[..., :3] = a2[..., :3] * (1 - brake[..., None]) + np.array((255, 40, 30.)) * brake[..., None]
        out = Image.fromarray(a2.round().clip(0, 255).astype(np.uint8), 'RGBA')
        glow.alpha_composite(_glow(brake, (255, 30, 20), 4, 0.85))
    res = Image.new('RGBA', out.size, (0, 0, 0, 0)); res.alpha_composite(glow); res.alpha_composite(out)
    res.alpha_composite(_glow(hm, (255, 210, 120), 1.2, 0.6))  # hot core
    return res


def recolor_black(Fc, al, mode, warm):
    sat = Fc.max(2) - Fc.min(2); lum = Fc.mean(2)
    wm = F.wheel_mask(F.WS)
    wt = F.wheel_mask(0.88); zone = F.wheel_mask(1.18)
    shell = np.clip((90 - sat) / 40, 0, 1) * (lum > 6) * (1 - wt) * (1 - zone * (1 - np.clip((lum - 35) / 25, 0, 1)))
    shell = np.array(Image.fromarray((shell * 255).astype(np.uint8)).filter(
        __import__('PIL.ImageFilter', fromlist=['x']).GaussianBlur(0.8))).astype(float) / 255 * (lum > 6)
    shadow = (lum <= 6) & (wm < 0.5)
    lo, hi, ak = VARIANTS[VAR][mode]
    lo = np.array(lo, float); hi = np.array(hi, float)
    # stretch the source luminance so most body is near lo and only lines / reflections reach hi
    t = np.clip((lum - 40) / 180, 0, 1) ** 1.6
    G = lo + (hi - lo) * t[..., None]
    if mode == 'night' and CUR['col'] in OUTLINE:
        # warning outline: panel lines / highlights take the warning colour, dark paint stays black
        oc = np.array(OUTLINE[CUR['col']], float)
        # paint sits at t 0.21-0.28 with alpha 0.3-0.6; lines are brighter (t > 0.29) or near-opaque
        w = np.maximum(np.clip((t - 0.285) / 0.06, 0, 1), np.clip((al - 0.82) / 0.12, 0, 1))
        # lower tailgate chrome strip stays silver (design note 2026-12-11): brightest line in its box
        IF0 = __import__('PIL.ImageFilter', fromlist=['x'])
        yy, xx = np.mgrid[0:t.shape[0], 0:t.shape[1]]
        sb = (xx >= STRIP[0]) & (xx < STRIP[2]) & (yy >= STRIP[1]) & (yy < STRIP[3])
        strip = np.array(Image.fromarray(((sb & (t > STRIP_T)) * 255).astype(np.uint8)).filter(IF0.MaxFilter(3))).astype(float) / 255
        CUR['strip'] = strip
        k = CUR.get('k', 1.0)                       # outline strength for this charge level
        w = (w * (1 - strip) * k)[..., None]
        G = G * (1 - w) + (oc * np.clip(0.45 + t + 0.2 * k, 0, 1)[..., None]) * w
    F2 = Fc * (1 - shell[..., None]) + G * shell[..., None]
    al2 = np.clip(al * (1 - shell) + al * ak * shell, 0, 1)
    if mode == 'night' and CUR['col'] in OUTLINE and CUR.get('dim', 1.0) < 1.0:
        # dim paint / glass / wheels as charge drops; outline lines and red lamps keep full brightness
        IFd = __import__('PIL.ImageFilter', fromlist=['x'])
        lampd = np.array(Image.fromarray(((sat > 60) * 255).astype(np.uint8)).filter(IFd.MaxFilter(3))).astype(float) / 255
        keep = np.maximum((w[..., 0] if w.ndim == 3 else w) * shell, lampd)   # outline = shell lines only (not wheels)
        dk = 1 - (1 - CUR['dim']) * (1 - keep)
        F2 = F2 * dk[..., None]
    if mode == 'night' and CUR['col'] in OUTLINE:
        # silhouette rim in the warning colour
        IF = __import__('PIL.ImageFilter', fromlist=['x'])
        A = Image.fromarray((al2 * 255).astype(np.uint8))
        Ab = np.array(A.filter(IF.GaussianBlur(1.6))).astype(float) / 255
        body = np.array(Image.fromarray(((lum > 6) * 255).astype(np.uint8)).filter(IF.MinFilter(3))) > 0  # no ground shadow
        # keep lamps (saturated pixels: red light bar, indicators) out of the rim, with a 2 px margin
        lampm = np.array(Image.fromarray(((sat > 60) * 255).astype(np.uint8)).filter(IF.MaxFilter(5))).astype(float) / 255
        rim = np.clip((al2 - Ab) * 4.0, 0, 1) * (1 - F.wheel_mask(1.12)) * (al2 > 0.2) * body * (1 - lampm) * (1 - CUR['strip'])
        oc = np.array(OUTLINE[CUR['col']], float)
        rk = 0.8 * CUR.get('k', 1.0)
        F2 = F2 * (1 - rim[..., None] * rk) + oc * rim[..., None] * rk
        al2 = np.clip(np.maximum(al2, rim * 0.9 * CUR.get('k', 1.0)), 0, 1)
    if mode == 'day':
        al2 = np.where(shadow, al2 * 0.55, al2)
    return F2, al2


def ensure_blank():
    os.makedirs(BLANK + 'drawable-hdpi', exist_ok=True)
    os.makedirs(BLANK + 'drawable-night-hdpi', exist_ok=True)
    b = Image.new('RGBA', (F.W, F.H), (0, 0, 0, 0))
    for d in ('drawable-hdpi', 'drawable-night-hdpi'):
        for pre in ('', 'y_', 'r_'):
            for i in range(21):
                p = BLANK + d + '/home_etc_battery_%s%02d.webp' % (pre, i)
                if not os.path.exists(p):
                    b.save(p, 'WEBP', lossless=True)


def build_day_own(i, col):
    """EV6_OWNART day frame: the upstream day frame rebuilt from upstream's own code (pixel-identical to the released
    frame outside the box column, checked 2026-12-14 on 00, 15, y_17, r_20) with the widget wheel fix applied, as on
    the night frames; the box column comes out empty (blank stock), then the drawn day box goes over it. Calipers are
    recoloured by the caller."""
    F._cache.clear(); F.recolor = _orig_recolor
    _IN_WIDGET[0] = True
    try:
        o = F.frame(i, 'day', col).convert('RGBA')
    finally:
        _IN_WIDGET[0] = False
    o.alpha_composite(OA.range_box('day'))
    return o


def build(i, mode, col):
    pre = {'c': '', 'y': 'y_', 'r': 'r_'}[col]
    rel = np.array(Image.open(os.path.join(REL, mode, 'home_etc_battery_%s%02d.webp' % (pre, i))).convert('RGBA')).astype(int)
    F._cache.clear(); F.recolor = _orig_recolor
    orig = np.array(F.frame(i, mode, col)).astype(int)
    vis, k = LEVEL.get(i, ('c', 1.0)) if mode == 'night' else (col, 1.0)
    F._cache.clear(); F.recolor = recolor_black; CUR['col'] = vis; CUR['k'] = k
    CUR['dim'] = DIMSETS[DIMSET].get(i, 1.0) if mode == 'night' else 1.0
    _IN_WIDGET[0] = True
    try:
        bimg = F.frame(i, mode, vis)
    finally:
        _IN_WIDGET[0] = False
    if mode == 'night':
        under = Image.new('RGBA', bimg.size, (0, 0, 0, 0))
        if i >= GLOW_FROM:
            under.alpha_composite(ground_glow(0.55 if i == 19 else 0.75))
        under.alpha_composite(far_tyre(CUR['dim']))      # behind the see-through body
        under.alpha_composite(bimg); bimg = under
    # lamps() (amber hazards / brake glow) dropped 2026-12-11: the design keeps the rear light bar and
    # indicators red at every level; only the car outline changes colour.
    blk = np.array(bimg).astype(int)
    pm = lambda a: a[..., :3] * a[..., 3:] / 255  # compare visible colour only (RGB under alpha 0 is junk)
    diff = np.maximum(np.abs(pm(rel) - pm(orig)).max(2), np.abs(rel[..., 3] - orig[..., 3]))
    box = np.zeros(diff.shape, bool); box[196:, 577:] = diff[196:, 577:] > 2
    out = np.where(box[..., None], rel, blk)
    if OWNART:                                   # the boxless build in the box column, then the drawn box over it
        out = blk.copy()
        o = Image.fromarray(out.astype(np.uint8), 'RGBA'); o.alpha_composite(OA.range_box(mode)); out = np.array(o).astype(int)
    outside = diff.copy(); outside[196:, 577:] = 0
    img, _ = calipers(Image.fromarray(out.astype(np.uint8), 'RGBA'))
    return img, int(outside.max())


if __name__ == '__main__':
    ensure_blank()
    what = sys.argv[1] if len(sys.argv) > 1 else 'preview'
    if len(sys.argv) > 2: VAR = sys.argv[2]
    if what == 'preview':
        shots = [(15, 'night', 'c', '25%'), (16, 'night', 'c', '20%'), (17, 'night', 'y', '15%'),
                 (18, 'night', 'y', '10%'), (19, 'night', 'r', '5%'), (20, 'night', 'r', '0%')]
        tiles = []
        for i, m, c, label in shots:
            im, d = build(i, m, c)
            t = Image.new('RGBA', im.size, (20, 23, 30, 255)); t.alpha_composite(im); tiles.append(t)
            print(f'{label}: rebuild-vs-release max diff outside box = {d}', flush=True)
        W, H = tiles[0].size
        IDw = __import__('PIL.ImageDraw', fromlist=['x'])
        sheet = Image.new('RGB', (W * 2 + 10, (H + 10) * 3), (8, 9, 12))
        for k, t in enumerate(tiles):
            tt = t.convert('RGB'); IDw.Draw(tt).text((8, 6), shots[k][3], fill=(230, 230, 230))
            sheet.paste(tt, ((k % 2) * (W + 10), (k // 2) * (H + 10)))
        os.makedirs(OUT, exist_ok=True)
        p = os.path.join(OUT, f'preview-{VAR}-dim-{DIMSET}.png'); sheet.save(p); print('preview:', p)
        zs = [tiles[k].convert('RGB').crop((20, 140, 340, 290)).resize((800, 375), Image.LANCZOS) for k in (0, 2, 5)]
        zsheet = Image.new('RGB', (800, 375 * 3 + 20), (8, 9, 12))
        for k, z in enumerate(zs):
            IDw.Draw(z).text((8, 6), shots[(0, 2, 5)[k]][3], fill=(230, 230, 230)); zsheet.paste(z, (0, k * 385))
        p2 = os.path.join(OUT, f'closeup-rear-{DIMSET}.png'); zsheet.save(p2); print('close-up:', p2)
    else:
        import shutil
        dd = os.path.join(OUT, 'files', 'day')
        os.makedirs(os.path.join(OUT, 'files', 'night'), exist_ok=True)
        if OWNART:
            # 2.0.0: day frames rebuilt with the drawn box; one drawn bolt (white, teal glow, green line) for both themes
            os.makedirs(dd, exist_ok=True)
            for c in ('c', 'y', 'r'):
                pre = {'c': '', 'y': 'y_', 'r': 'r_'}[c]
                for i in range(21):
                    im, px = calipers(build_day_own(i, c))
                    im.save(os.path.join(dd, 'home_etc_battery_%s%02d.webp' % (pre, i)), 'WEBP', lossless=True, method=6, quality=100)
                    print(f'day {c} {i:02d}: drawn box, {px} caliper px -> {CALIPER}', flush=True)
            bolt = OA.bolt(*OA.BOLT_PNG)
            for m in ('day', 'night'):
                bolt.save(os.path.join(OUT, 'files', m, 'ev_etc_battery_s_charging.png'), optimize=True)
        else:
            # day (light theme) = upstream v1.3.0 frames unchanged; charging bolt PNGs unchanged
            shutil.copytree(os.path.join(REL, 'day'), dd, dirs_exist_ok=True)
            for fn in sorted(os.listdir(dd)):
                if fn.startswith('home_etc_battery_'):
                    im, px = calipers(Image.open(os.path.join(dd, fn)).convert('RGBA'))
                    im.save(os.path.join(dd, fn), 'WEBP', lossless=True, method=6, quality=100)
                    print(f'day {fn}: {px} caliper px -> {CALIPER}', flush=True)
            outline_bolt(Image.open(os.path.join(REL, 'night', 'ev_etc_battery_s_charging.png'))).save(
                os.path.join(OUT, 'files', 'night', 'ev_etc_battery_s_charging.png'), optimize=True)
        n = 0
        for m in ('night',):
            for c in ('c', 'y', 'r'):
                pre = {'c': '', 'y': 'y_', 'r': 'r_'}[c]
                for i in range(21):
                    im, d = build(i, m, c)
                    im.save(os.path.join(OUT, 'files', m, 'home_etc_battery_%s%02d.webp' % (pre, i)), 'WEBP', lossless=True, method=6, quality=100)
                    n += 1
                    print(f'[{n:3}/126] {m} {c} {i:02d} diff={d}', flush=True)
        print('done:', os.path.join(OUT, 'files'))
