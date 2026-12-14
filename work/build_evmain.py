#!/usr/bin/env python3
"""Main EV screen battery view (layout_evmain_view_battery_progress.xml) as the black EV6, in three parts.

The app draws, in a 450x255 px box:  body picture -> level picture (240x75 at 105,108) -> cover picture.
  bg     = black EV6 (home-widget look, plain: no warning outline, no dimming, calipers in the package's colour
           (EV6_CALIPER: purple or green), far tyre)
  levels = battery slab in the EV6 floor (upstream frames.py slab geometry), stock EV-screen colours and
           stock fill fractions, 21 levels x cyan / yellow / red, each cropped to the app's 240x75 box
  cover  = what sits in front of the battery: faint body tint over the slab + the near-side wheels
Night only (design note). Nothing here is installed anywhere; this writes pictures + a preview.

usage: python -P build_evmain.py <HKMC_TAppEV3.apk> <outdir> [scale=0.75]
"""
import io, os, sys, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_black as BB  # noqa: E402
import evart  # noqa: E402
F = BB.F

apk, outdir = sys.argv[1], sys.argv[2]
K = float(sys.argv[3]) if len(sys.argv) > 3 else 0.75
os.makedirs(os.path.join(outdir, 'levels'), exist_ok=True)
z = zipfile.ZipFile(apk); N = 'res/drawable-night-nodpi/'
L = lambda n: Image.open(io.BytesIO(z.read(N + n))).convert('RGBA')

CW, CH = 450, 255                    # battery view, px (300x170dp)
BOX = (105, 108, 345, 183)           # level picture: 160x50dp at marginStart 70dp / marginTop 72dp
SETS = {'c': 'ev_etc_battery_', 'y': 'ev_etc_battery_y_', 'r': 'ev_etc_battery_r_'}

# ---------- stock level pictures: colours and fill fraction per index ----------
def faces(a):
    solid = a[..., 3] > 200; lum = a[..., :3].mean(2); sat = a[..., :3].max(2).astype(int) - a[..., :3].min(2)
    return solid, lum, sat

def stock_palette(prefix):
    full = np.array(L(prefix + '00.webp')).astype(int); empty = np.array(L(prefix + '20.webp')).astype(int)
    s, lum, sat = faces(full); fill = s & (sat > 45)
    thr = (np.percentile(lum[fill], 8) + np.percentile(lum[fill], 92)) / 2
    top, side = fill & (lum > thr), fill & (lum <= thr)
    xs = np.nonzero(top.any(0))[0]; x0, x1 = xs.min(), xs.max(); w = x1 - x0
    med = lambda m: tuple(int(v) for v in np.median(full[m][:, :3], 0))
    xx = np.arange(full.shape[1])[None, :]
    a_, b_ = med(top & (xx < x0 + 0.2 * w)), med(top & (xx > x1 - 0.2 * w))
    s2, lum2, sat2 = faces(empty); grey = s2 & (sat2 <= 25)
    thr2 = (np.percentile(lum2[grey], 8) + np.percentile(lum2[grey], 92)) / 2
    med2 = lambda m: tuple(int(v) for v in np.median(empty[m][:, :3], 0))
    return (a_, b_, med(side), med2(grey & (lum2 > thr2)), med2(grey & (lum2 <= thr2)))

def stock_fill(prefix, i):
    """Filled share of the slab's TOP FACE, by area (not skewed by the slanted fill edge)."""
    a = np.array(L('%s%02d.webp' % (prefix, i))).astype(int)
    s, lum, sat = faces(a)
    fill, grey = s & (sat > 45), s & (sat <= 45)
    ft = fill & (lum > (np.percentile(lum[fill], 8) + np.percentile(lum[fill], 92)) / 2) if fill.sum() > 50 else fill & False
    gt = grey & (lum > 158) if grey.sum() > 50 else grey & False
    return ft.sum() / max(ft.sum() + gt.sum(), 1)

for col, pre in SETS.items():
    F.PAL[('night', col)] = stock_palette(pre)
    print(f'stock colours {pre}NN: {F.PAL[("night", col)]}', flush=True)
    print(f'  stock fill by index 00..20: {[round(float(stock_fill(pre, i)), 2) for i in range(21)]}', flush=True)
# Stock levels are linear, 5 % per index (measured 2026-12-11: yellow and red exactly; cyan down to index 15,
# then it flattens near 0.20 for 16-19). We draw every set linear, so a level always shows its real charge.
TARGET = [(20 - i) / 20 for i in range(21)]

# ---------- black EV6 parts on the widget canvas ----------
BB.ensure_blank(); F._cache.clear(); F.recolor = BB.recolor_black
BB.CUR.update({'col': 'c', 'k': 1.0, 'dim': 1.0})
car, ncal = BB.calipers(F.car_layer('night', False))
# Far-side (driver's side) tyres, behind the see-through body. Rear = the widget's (BB.FAR_TYRE). Front added
# 2026-12-11 (design note: the stock picture has a front driver's-side tyre, the EV6 did not): the near front wheel
# shifted by the rear pair's across-car offset, both shrunk by the front/rear wheel size ratio (estimate).
_nr, _nf = F.WHEELS; _kS = F.K * F.S
_ratio = ((_nf[2] / _nr[2]) + (_nf[3] / _nr[3])) / 2
_rc, _fc = F.P(_nr[0], _nr[1]), F.P(_nf[0], _nf[1])
_rear = BB.FAR_TYRE
_def = '%.1f,%.1f,%.1f,%.1f' % (_fc[0] + (_rear[0] - _rc[0]) * _ratio, _fc[1] + (_rear[1] - _rc[1]) * _ratio, _rear[2] * _ratio, _rear[3] * _ratio)
FAR_FRONT = tuple(float(v) for v in os.environ.get('EV6_FARFRONT', _def).split(','))
print(f'far-side tyres (widget canvas cx,cy,rx,ry): rear {_rear}, front {tuple(round(v, 1) for v in FAR_FRONT)} (ratio {_ratio:.2f})', flush=True)
# Opacity of the two far-side tyres. 1.1.0 drew them solid; design note 2026-12-11 after the car test: "just a bit too
# solid behind the wireframe model", picked 35 % from a four-way preview, then "make the opacity 45% instead of
# 35%" (1.1.1).
FAR_OPACITY = float(os.environ.get('EV6_FAROPACITY', '0.45'))

def _faded(layer):
    a = np.array(layer).astype(float); a[..., 3] *= FAR_OPACITY
    return Image.fromarray(a.round().astype(np.uint8), 'RGBA')

bg_w = Image.new('RGBA', car.size, (0, 0, 0, 0)); bg_w.alpha_composite(_faded(BB.far_tyre(1.0)))
BB.FAR_TYRE = FAR_FRONT; bg_w.alpha_composite(_faded(BB.far_tyre(1.0))); BB.FAR_TYRE = _rear
ref_w = bg_w.copy(); ref_w.alpha_composite(car)             # far tyres + the car as drawn: used for placement only
# The car on the BODY picture (1.1.1, art direction after the car test; steps and history in evart.py):
#   top front of each wheel: tyre solid to its oval, seam and wheel-well sliver closed (top_front);
#   lower front: the tyre ends at a smooth cut and the solid floor ring is gone, nothing dark at the bottom front,
#   cast shadow under the tyre feathered out behind the centre line (smooth_front);
#   the cast shadow under the sill runs straight on to the front of the tyre (shadow_to_tyre; a mock-up).
# The cover picture below is still made from the car as drawn (`car`), so it is the same as in 1.1.0.
WHEELS_W = [(*F.P(wx, wy), rx * _kS, ry * _kS) for wx, wy, rx, ry in F.WHEELS]
_GB = tuple(float(v) for v in F.GB)
SHADOW_SLOPE = -0.16                 # the shadow band under the sill, y per x: top edge -0.147, lower edge -0.172
car_body = evart.top_front(car, WHEELS_W, backdrop=_GB)
car_body = evart.shadow_to_tyre(evart.smooth_front(car_body, WHEELS_W, backdrop=_GB, ahead=(1.0, 1.3)),
                                car_body, WHEELS_W, slope=SHADOW_SLOPE)
# "two very light lines so that the tires don't look like the whole car is floating on the blue" (a paint-over): a faint ground line under each near-side tyre. Per wheel: start and end as (tyre radii from
# the wheel's centre line, tyre radii below its lowest point) and the opacity, set so the finished picture measures
# like the paint-over: rear x 144.0-171.6, 17 % at its strongest; front x 367.8-391.8, 29 % (450x255 px).
GROUND_LINES = ((-0.78, 0.047, 0.10, -0.021, 0.18), (-0.765, 0.058, 0.19, -0.029, 0.32))      # rear, front
for (_cx, _cy, _rx, _ry), (_u0, _d0, _u1, _d1, _op) in zip(WHEELS_W, GROUND_LINES):
    car_body = evart.ground_line(car_body, (_cx + _u0 * _rx, _cy + (1 + _d0) * _ry), (_cx + _u1 * _rx, _cy + (1 + _d1) * _ry),
                                 opacity=_op, width=2.5, fade=4.0)
bg_w.alpha_composite(car_body)
print(f'far-side tyre opacity {FAR_OPACITY}; body car: top_front + smooth_front + shadow_to_tyre (slope {SHADOW_SLOPE}) + {len(GROUND_LINES)} ground lines', flush=True)
sl_full = F.slab(1.0, 'night', 'c')
sm = np.array(sl_full.getchannel('A')).astype(float) / 255
occ = F.occlusion_mask() if F.OCC_ON else np.zeros(sm.shape)

# Part of the slab's rear end is hidden behind the rear wheel arch (occ). Fill by the VISIBLE top face, so the
# share of battery you can see that is coloured equals the charge (design note 2026-12-11: 15 % and 5 % looked the same).
_top = np.array(F.slab_top_mask()) > 127
_n0, _n1, _f0 = (np.array(F.P(*p)) for p in (F.N0, F.N1, F.F0))
_ys, _xs = np.nonzero(_top)
_sw = np.linalg.solve(np.column_stack([_n1 - _n0, _f0 - _n0]), np.vstack([_xs - _n0[0], _ys - _n0[1]]))
_s = np.clip(_sw[0], 0, 1); _wt = 1 - occ[_ys, _xs]
_o = np.argsort(_s); _cum = np.cumsum(_wt[_o]) / _wt.sum()
FILLS = [1.0 if t >= 1 else 0.0 if t <= 0 else float(_s[_o][np.searchsorted(_cum, t)]) for t in TARGET]
print(f'slab top face hidden by the wheel arches: {1 - _wt.sum() / len(_wt):.0%}', flush=True)
print('drawn fill along the slab for a visible share of 100..0 %:', [round(v, 2) for v in FILLS], flush=True)
ca = np.array(car).astype(float)
dil = np.array(sl_full.getchannel('A').filter(ImageFilter.MaxFilter(9))).astype(float) / 255
tint = ca.copy(); tint[..., 3] *= sm * F.GZ
wl = ca.copy(); wl[..., 3] *= F.wheel_mask(1.0) * dil
cov_w = Image.new('RGBA', car.size, (0, 0, 0, 0))
cov_w.alpha_composite(Image.fromarray(tint.round().astype(np.uint8), 'RGBA'))
cov_w.alpha_composite(Image.fromarray(wl.round().astype(np.uint8), 'RGBA'))

def cut_occ(im):                     # nothing of the battery or cover shows inside the wheel-arch ellipses
    a = np.array(im).astype(float); a[..., 3] *= (1 - occ); return Image.fromarray(a.round().astype(np.uint8), 'RGBA')
cov_w = cut_occ(cov_w)
print(f'EV6 parts on widget canvas {car.size}; caliper px -> purple {ncal}', flush=True)

# ---------- placement in the 450x255 box ----------
def bbox(im, thr):
    a = np.array(im.getchannel('A')); ys, xs = np.nonzero(a > thr); return xs.min(), ys.min(), xs.max(), ys.max()

def contacts(im, windows):
    a = np.array(im.convert('RGBA')).astype(int); pts = []
    for x0, x1 in windows:
        reg = a[:, max(x0, 0):x1]; ys, xs = np.nonzero((reg[..., 3] > 200) & (reg[..., :3].max(2) < 90))
        j = ys.argmax(); pts.append((int(max(x0, 0) + xs[j]), int(ys[j])))
    return pts

stock_bg, stock_cov = L('ev_ic_battery_bg_suv_nor.webp'), L('ev_ic_battery_cover_suv.webp')
sc = contacts(stock_cov, ((92, 172), (331, 411)))          # stock suv tyre centres are x 132 and 371
cb, sb = bbox(ref_w, 8), bbox(sl_full, 8)
# x: slab inside the level box and the whole car inside the view
lo = max(1 - cb[0] * K, BOX[0] + 1 - sb[0] * K); hi = min(CW - 2 - cb[2] * K, BOX[2] - 2 - sb[2] * K)
assert lo <= hi, f'scale {K} does not fit: x offset must be >= {lo:.1f} and <= {hi:.1f}'
OX = round((lo + hi) / 2)
hub = [(F.P(*F.RH)[0] * K + OX), (F.P(*F.FH)[0] * K + OX)]

def place(im, oy):
    s = im.resize((round(im.size[0] * K), round(im.size[1] * K)), Image.LANCZOS)
    o = Image.new('RGBA', (CW, CH), (0, 0, 0, 0)); o.alpha_composite(s, (OX, oy)); return o

nc0 = contacts(place(ref_w, 0), [(int(h - 34), int(h + 34)) for h in hub])
oy = round(np.mean([p[1] for p in sc]) - np.mean([p[1] for p in nc0]))
oy_lo = int(np.ceil(BOX[1] + 1 - sb[1] * K)); oy_hi = int(np.floor(BOX[3] - 2 - sb[3] * K))
OY = min(max(oy, oy_lo), oy_hi)
print(f'scale {K}; offset ({OX},{OY}) (tyre match wanted y {oy:+d}, slab-in-box allows {oy_lo}..{oy_hi})', flush=True)
# the art work on the body picture was judged at this placement (the one 1.1.0 shipped with)
assert K != 0.75 or (OX, OY) == (-19, 16), f'placement moved: ({OX},{OY}), 1.1.0 had (-19,16)'
bg, cover = place(bg_w, OY), place(cov_w, OY)
nc = contacts(bg, [(int(h - 34), int(h + 34)) for h in hub])
print(f'tyre contacts: stock suv {sc}, EV6 {nc};  EV6 car bbox {bbox(bg, 8)}', flush=True)
bg_day = None
SPOILER_DARKNESS = 0.75                # option C, design note 2026-12-14
if BB.OWNART:
    # 2.0.0 (design note 2026-12-14): the rear inner fender well dark along the art's own fender outline, in BOTH themes
    # ("It should be darkened along the same curveline"; at night the road showed through it as a blue triangle),
    # front wheel never touched; the day body has no far-side tyres ("no far side tires on the light background").
    _r = []
    bg = BB.OA.rear_well(bg, _r)
    _day_w = Image.new('RGBA', car.size, (0, 0, 0, 0)); _day_w.alpha_composite(car_body)
    bg_day = BB.OA.rear_well(place(_day_w, OY), _r)
    # day only: the see-through gap under the rear spoiler as a shadow, lighter than at night (design note: "It should be a
    # shadow in the light version as well, just not as dark"; of three strengths, C was picked, 75 % of night darkness)
    bg_day = BB.OA.spoiler_shadow(bg_day, SPOILER_DARKNESS, _r)
    print('rear well: night ' + _r[0] + ' | day ' + _r[1] + ' | day ' + _r[2], flush=True)

# ---------- level pictures ----------
def level(i, col):
    sl = place(cut_occ(F.slab(FILLS[i], 'night', col)), OY)
    a = np.array(sl.getchannel('A')); out = a.copy(); out[BOX[1]:BOX[3], BOX[0]:BOX[2]] = 0
    assert out.max() == 0, 'slab reaches outside the level box'
    return sl.crop(BOX)

frames = {}
for col, pre in SETS.items():
    for i in range(21):
        fr = level(i, col); frames[(col, i)] = fr
        fr.save(os.path.join(outdir, 'levels', '%s%02d.webp' % (pre, i)), 'WEBP', lossless=True, method=6, quality=100)
    chk = []
    for i in range(21):                                    # check: coloured share of the visible top face
        a = np.array(frames[(col, i)]).astype(int); s_, lum_, sat_ = faces(a)
        pa, pb, ps = (np.mean(c) for c in F.PAL[('night', col)][:3])     # top a, top b, side brightness
        ft = s_ & (sat_ > 45) & (lum_ > (ps + min(pa, pb)) / 2); gt = s_ & (sat_ <= 45) & (lum_ > 158)
        chk.append(round(ft.sum() / max(ft.sum() + gt.sum(), 1), 2))
    print(f'levels {pre}00..20 written; visible coloured share: {chk}', flush=True)
bg.save(os.path.join(outdir, 'ev6_bg.webp'), 'WEBP', lossless=True, method=6, quality=100)
cover.save(os.path.join(outdir, 'ev6_cover.webp'), 'WEBP', lossless=True, method=6, quality=100)

# ---------- preview: stock suv screen vs EV6, same levels ----------
def font(sz):
    try: return ImageFont.truetype('C:/Windows/Fonts/tahoma.ttf', sz)
    except Exception: return ImageFont.load_default()

def screen(b, lv, c, pct):
    s = Image.new('RGBA', (CW, CH), (10, 10, 12, 255))
    ImageDraw.Draw(s).polygon([(0, 150), (CW, 95), (CW, 200), (0, 255)], fill=(52, 104, 210, 255))   # road stand-in
    s.alpha_composite(b); s.alpha_composite(lv, BOX[:2]); s.alpha_composite(c)
    d = ImageDraw.Draw(s)                                   # text spots read off the 46 % photo (approximate)
    d.text((187, 84), 'Battery', font=font(19), fill=(235, 235, 235), anchor='mm')
    d.text((200, 124), pct, font=font(44), fill=(235, 235, 235), anchor='mm')
    return s.convert('RGB')

shots = [('c', 0, '100%'), ('c', 5, '75%'), ('c', 11, '46%'), ('y', 17, '15%'), ('r', 19, '5%')]
sheet = Image.new('RGB', (CW * 2 + 10, (CH + 22) * len(shots)), (45, 45, 45)); d = ImageDraw.Draw(sheet)
for r, (col, i, pct) in enumerate(shots):
    y = r * (CH + 22)
    d.text((4, y + 4), f'STOCK suv, {SETS[col]}{i:02d}', fill=(255, 255, 0)); d.text((CW + 14, y + 4), f'EV6 three-part, same level', fill=(255, 255, 0))
    sheet.paste(screen(stock_bg, L('%s%02d.webp' % (SETS[col], i)), stock_cov, pct), (0, y + 20))
    sheet.paste(screen(bg, frames[(col, i)], cover, pct), (CW + 10, y + 20))
p = os.path.join(outdir, 'preview_evmain_v3.png'); sheet.save(p); print('preview', p, flush=True)
big = screen(bg, frames[('c', 11)], cover, '46%').resize((CW * 2, CH * 2), Image.LANCZOS)
p2 = os.path.join(outdir, 'zoom_evmain_v3.png'); big.save(p2); print('zoom', p2, flush=True)

# ---------- charging picture: the stock bolt, moved to the centre of the EV6 battery you can see ----------
def top_face(a, col):
    s_, lum_, sat_ = faces(a.astype(int)); pa, pb, ps = (np.mean(c) for c in F.PAL[('night', col)][:3])
    return s_ & (sat_ > 45) & (lum_ > (ps + min(pa, pb)) / 2)

st_ch = L('ev_etc_battery_charging.webp'); ca_ = np.array(st_ch)
ys_, xs_ = np.nonzero(ca_[..., 3] > 0); bolt = st_ch.crop((xs_.min(), ys_.min(), xs_.max() + 1, ys_.max() + 1))
st_top = top_face(np.array(L('ev_etc_battery_00.webp')), 'c'); my_top = top_face(np.array(frames[('c', 0)]), 'c')
ty, tx = np.nonzero(my_top); cxy = (tx.mean(), ty.mean())
bs = float(np.clip((my_top.sum() / st_top.sum()) ** 0.5, 0.7, 1.0))          # bolt size follows the battery size
bolt2 = bolt.resize((max(1, round(bolt.size[0] * bs)), max(1, round(bolt.size[1] * bs))), Image.LANCZOS)
charging = Image.new('RGBA', st_ch.size, (0, 0, 0, 0))
charging.alpha_composite(bolt2, (round(cxy[0] - bolt2.size[0] / 2), round(cxy[1] - bolt2.size[1] / 2)))
charging = BB.outline_bolt(charging)     # 1.2.0: same 1 px neon green line as the widget bolt (it got lost on the slab)
if BB.OWNART:
    # 2.0.0: a drawn bolt (work/own_art.py, v2 approved 2026-12-14) in place of the stock one, same centre (the middle
    # of the battery top you can see); 15 px tall, as in the approved preview.
    charging = BB.OA.bolt(st_ch.size, cxy, 15, glow=1.6)
print(f'charging bolt: stock {bolt.size} centred ({xs_.mean():.0f},{ys_.mean():.0f}) -> {bolt2.size} (x{bs:.2f}) centred ({cxy[0]:.0f},{cxy[1]:.0f}) in the level box', flush=True)

# ---------- full replacement set, named and sized like the app's own night pictures ----------
RES = os.path.join(outdir, 'res', 'drawable-night-nodpi'); os.makedirs(RES, exist_ok=True)
put = {}
for body in ('hatch', 'suv', 'ce_sedan'):                 # the app picks a body style at run time: all three = EV6
    put[f'ev_ic_battery_bg_{body}_nor.webp'] = bg
    put[f'ev_ic_battery_bg_{body}_war.webp'] = bg       # low-battery body: plain black EV6 (design note: no colour change)
    put[f'ev_ic_battery_cover_{body}.webp'] = cover
for col, pre in SETS.items():
    for i in range(21): put['%s%02d.webp' % (pre, i)] = frames[(col, i)]
# Electric Use screen: same body/cover pictures and the same level box, but 348x99 level pictures (the app
# squeezes them into the box), so they are our level pictures resized. Stock colours of those sets, for the record:
for pre, col in (('ev_etc_battery_s_', 'c'), ('ev_etc_battery_s_r_', 'r')):
    sp = stock_palette(pre); size = L(pre + '00.webp').size
    print(f'{pre}NN {size}: stock colours {sp[:3]} vs ours {F.PAL[("night", col)][:3]}', flush=True)
    for i in range(21): put['%s%02d.webp' % (pre, i)] = frames[(col, i)].resize(size, Image.LANCZOS)
put['ev_etc_battery_charging.webp'] = charging
if BB.OWNART:
    # Electric Use screen bolt (348x99, the level pictures' size). 1.2.0 left the stock one; the public package must
    # replace it (upstream's tool needs every core entry). Centred on the battery top of our resized cyan level
    # picture, scaled from the main-screen bolt by the picture height (99 / 75).
    s_size = L('ev_etc_battery_s_charging.webp').size
    s_top = top_face(np.array(frames[('c', 0)].resize(s_size, Image.LANCZOS)), 'c'); sy, sx = np.nonzero(s_top)
    sk = s_size[1] / st_ch.size[1]
    put['ev_etc_battery_s_charging.webp'] = BB.OA.bolt(s_size, (sx.mean(), sy.mean()), round(15 * sk), glow=1.6 * sk)
    print(f'Electric Use bolt: {s_size}, centre ({sx.mean():.1f},{sy.mean():.1f}), height {round(15 * sk)}', flush=True)
import hashlib
lines = []
for name, im in sorted(put.items()):
    stock_size = L(name).size                              # KeyError here = the app has no such night picture
    assert im.size == stock_size, f'{name}: {im.size} != stock {stock_size}'
    pth = os.path.join(RES, name); im.save(pth, 'WEBP', lossless=True, method=6, quality=100)
    lines.append('%s  %6d  %dx%d  %s' % (hashlib.md5(open(pth, 'rb').read()).hexdigest(), os.path.getsize(pth), im.size[0], im.size[1], name))
open(os.path.join(outdir, 'MANIFEST.txt'), 'w', newline='\n').write('\n'.join(lines) + '\n')
print(f'replacement set: {len(put)} pictures in {RES} (+ MANIFEST.txt)', flush=True)
if BB.OWNART:
    # 2.0.0 package layout, read by upstream's bin/lp-ev6ev (v1.4.1, MIT): files/ev/<day|night>/<name>, 110 per theme,
    # the car under the hatch names (lp-ev6ev reuses them for the generic, suv, ce_sedan, sedan and 1ttruck layers).
    # Day = the night pictures (design note 2026-12-14: "Your black car in day too"), except the two body pictures: no
    # far-side tyres on the light background (pick B).
    DAY = 'res/drawable-nodpi/'
    ev_names = ['ev_ic_battery_bg_hatch_nor.webp', 'ev_ic_battery_bg_hatch_war.webp', 'ev_ic_battery_cover_hatch.webp',
                'ev_etc_battery_charging.webp', 'ev_etc_battery_s_charging.webp']
    ev_names += ['ev_etc_battery_%s%02d.webp' % (p, i) for p in ('', 'y_', 'r_', 's_', 's_r_') for i in range(21)]
    ev_lines = []
    for m, sub in (('night', N), ('day', DAY)):
        d = os.path.join(outdir, 'files', 'ev', m); os.makedirs(d, exist_ok=True)
        for name in ev_names:
            stock_size = Image.open(io.BytesIO(z.read(sub + name))).size
            assert put[name].size == stock_size, f'{m} {name}: {put[name].size} != stock {stock_size}'
            pth = os.path.join(d, name)
            if m == 'day' and name.startswith('ev_ic_battery_bg_'):
                bg_day.save(pth, 'WEBP', lossless=True, method=6, quality=100)      # day body: no far-side tyres
            elif m == 'night':
                put[name].save(pth, 'WEBP', lossless=True, method=6, quality=100)
            else:
                open(pth, 'wb').write(open(os.path.join(outdir, 'files', 'ev', 'night', name), 'rb').read())
            ev_lines.append('%s  %s/%s' % (hashlib.md5(open(pth, 'rb').read()).hexdigest(), m, name))
    open(os.path.join(outdir, 'files', 'ev', 'MANIFEST.txt'), 'w', newline='\n').write('\n'.join(ev_lines) + '\n')
    print(f'public set: {len(ev_lines)} pictures in {os.path.join(outdir, "files", "ev")} (day = night, except the body)', flush=True)

# preview of the extras
def scr2(b, lv, c, extra=None):
    s = Image.new('RGBA', (CW, CH), (10, 10, 12, 255))
    ImageDraw.Draw(s).polygon([(0, 150), (CW, 95), (CW, 200), (0, 255)], fill=(52, 104, 210, 255))
    s.alpha_composite(b); s.alpha_composite(lv, BOX[:2])
    if extra is not None: s.alpha_composite(extra, BOX[:2])
    s.alpha_composite(c); return s.convert('RGB')
ex = [('stock, charging', scr2(stock_bg, L('ev_etc_battery_05.webp'), stock_cov, st_ch)), ('EV6, charging (bolt moved)', scr2(bg, frames[('c', 5)], cover, charging)),
      ('stock, low battery (red body)', scr2(L('ev_ic_battery_bg_suv_war.webp'), L('ev_etc_battery_r_19.webp'), stock_cov)), ('EV6, low battery (plain black)', scr2(bg, frames[('r', 19)], cover))]
sh = Image.new('RGB', (CW * 2 + 10, (CH + 22) * 2), (45, 45, 45)); d = ImageDraw.Draw(sh)
for k, (t, im) in enumerate(ex):
    x, y = (k % 2) * (CW + 10), (k // 2) * (CH + 22); sh.paste(im, (x, y + 20)); d.text((x + 4, y + 4), t, fill=(255, 255, 0))
p3 = os.path.join(outdir, 'preview_evmain_extras_v1.png'); sh.save(p3); print('extras preview', p3, flush=True)
print('done', flush=True)
