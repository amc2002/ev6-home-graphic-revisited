#!/usr/bin/env python3
"""Mockups of every screen, drawn from the PATCHED apps that check_public.py makes by running upstream's install
scripts with the package's own ARM bin/ev6patch (out-public/run-<variant>-arm/*.out.apk).

usage: [EV6_CALIPER=green|purple] python -P mockups_public.py <outdir>

Writes five sheets per package: home widget night / day, EV screen night / day, Electricity Use night + day.
What is real: every picture of the car, battery, Range box and bolt is read from the patched app the car would get.
What is a stand-in: the backgrounds behind them (screen colour, and on the EV screen the road band), which the
head unit draws itself; their colours here are guesses or averages, said on each sheet.
"""
import io, os, sys, zipfile
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import package_public as PP  # noqa: E402

RUN = os.path.join(os.path.dirname(HERE), 'out-public', f'run-{PP.VARIANT}-arm')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'out-public')
L = zipfile.ZipFile(os.path.join(RUN, 'Launcher_WP3.out.apk'))
E = zipfile.ZipFile(os.path.join(RUN, 'HKMC_TAppEV3.out.apk'))
pic = lambda z, n: Image.open(io.BytesIO(z.read(n))).convert('RGBA')
TAG = f"{PP.V['name']} {PP.VER} ({PP.V['id']})"

WBG = {'night': (20, 23, 30), 'day': (235, 238, 242)}                 # stand-ins: widget screen colour
EBG = {'night': ((10, 10, 12), (52, 104, 210)), 'day': ((236, 238, 242), (148, 173, 226))}   # stand-ins: EV screen, road
WD = {'night': 'res/drawable-night-hdpi/', 'day': 'res/drawable-hdpi/'}
ED = {'night': 'res/drawable-night-nodpi/', 'day': 'res/drawable-nodpi/'}


def frame_name(i):
    return 'home_etc_battery_%s%02d.webp' % ('' if i < 16 else 'y_' if i < 18 else 'r_', i)


def widget(m, i, charging=False):
    s = Image.new('RGBA', (798, 318), WBG[m] + (255,)); s.alpha_composite(pic(L, WD[m] + frame_name(i)))
    if charging: s.alpha_composite(pic(L, WD[m] + 'ev_etc_battery_s_charging.png'), (150, 121))
    return s.convert('RGB')


def ev(m, lv, war=False, charging=False):
    bgc, road = EBG[m]
    s = Image.new('RGBA', (450, 255), bgc + (255,)); ImageDraw.Draw(s).polygon([(0, 150), (450, 95), (450, 200), (0, 255)], fill=road + (255,))
    # the layers the app has in each theme: night = suv layers (as found on the test car); day = generic (day-only)
    body = ('ev_ic_battery_bg_suv_' if m == 'night' else 'ev_ic_battery_bg_') + ('war' if war else 'nor') + '.webp'
    cover = 'ev_ic_battery_cover_suv.webp' if m == 'night' else 'ev_ic_battery_cover.webp'
    s.alpha_composite(pic(E, ED[m] + body)); s.alpha_composite(pic(E, ED[m] + lv), (105, 108))
    if charging: s.alpha_composite(pic(E, ED[m] + 'ev_etc_battery_charging.webp'), (105, 108))
    s.alpha_composite(pic(E, ED[m] + cover)); return s.convert('RGB')


def euse(m, lv, charging=False):
    bgc, _ = EBG[m]
    s = Image.new('RGBA', (348, 99), bgc + (255,)); s.alpha_composite(pic(E, ED[m] + lv))
    if charging: s.alpha_composite(pic(E, ED[m] + 'ev_etc_battery_s_charging.webp'))
    return s.convert('RGB')


def sheet(title, note, tiles, cols, scale, path):
    tw, th = int(tiles[0][1].size[0] * scale), int(tiles[0][1].size[1] * scale); pad = 12
    rows = (len(tiles) + cols - 1) // cols
    W = cols * tw + (cols + 1) * pad; H = 54 + rows * (th + 18 + pad) + pad
    sh = Image.new('RGB', (W, H), (45, 45, 45)); d = ImageDraw.Draw(sh)
    d.text((pad, 8), title, fill=(255, 255, 255)); d.text((pad, 26), note, fill=(200, 200, 200))
    for k, (lab, im) in enumerate(tiles):
        x = pad + (k % cols) * (tw + pad); y = 54 + (k // cols) * (th + 18 + pad)
        d.text((x, y), lab, fill=(255, 255, 0)); sh.paste(im.resize((tw, th), Image.LANCZOS), (x, y + 16))
    sh.save(path); print('mockup:', path, sh.size, flush=True)


os.makedirs(OUT, exist_ok=True)
lv = [(0, '100%'), (5, '75%'), (10, '50%'), (14, '30%'), (15, '25%'), (16, '20%'), (17, '15%'), (18, '10%'), (19, '5%'), (20, '0%')]
src = 'Drawn from the patched Launcher_WP3.apk (package installed with its own ARM bin/ev6patch). '
for m in ('night', 'day'):
    tiles = [(f'{p}', widget(m, i)) for i, p in lv] + [(f'{p} charging', widget(m, i, True)) for i, p in ((5, '75%'), (15, '25%'), (20, '0%'))]
    sheet(f'{TAG}: home widget, {m} theme', src + f'Screen colour behind the frames is a stand-in {WBG[m]}.',
          tiles, 3, 0.6, os.path.join(OUT, f'mockup-{PP.VARIANT}-widget-{m}.png'))
evl = [('ev_etc_battery_00.webp', '100%', False), ('ev_etc_battery_05.webp', '75%', False), ('ev_etc_battery_10.webp', '50%', False),
       ('ev_etc_battery_15.webp', '25%', False), ('ev_etc_battery_y_16.webp', '20% (yellow set)', True),
       ('ev_etc_battery_y_18.webp', '10% (yellow set)', True), ('ev_etc_battery_r_19.webp', '5% (red set)', True),
       ('ev_etc_battery_r_20.webp', '0% (red set)', True)]
src = 'Drawn from the patched HKMC_TAppEV3.apk. Low levels use the low-battery body layer (_war). '
for m in ('night', 'day'):
    tiles = [(p, ev(m, n, war)) for n, p, war in evl] + [(f'{p} charging', ev(m, n, war, True)) for n, p, war in (evl[1], evl[3], evl[7])]
    sheet(f'{TAG}: Electric Vehicle screen, {m} theme ({"suv" if m == "night" else "generic"} layers)',
          src + f'Screen {EBG[m][0]} and road band {EBG[m][1]} are stand-ins (the app draws its own).',
          tiles, 3, 1.4, os.path.join(OUT, f'mockup-{PP.VARIANT}-evscreen-{m}.png'))
tiles = []
for m in ('night', 'day'):
    tiles += [(f'{m} {p}', euse(m, n)) for n, p in (('ev_etc_battery_s_00.webp', '100%'), ('ev_etc_battery_s_10.webp', '50%'),
                                                     ('ev_etc_battery_s_15.webp', '25%'), ('ev_etc_battery_s_r_18.webp', '10% (red set)'),
                                                     ('ev_etc_battery_s_r_20.webp', '0% (red set)'))]
    tiles += [(f'{m} 25% charging', euse(m, 'ev_etc_battery_s_15.webp', True))]
sheet(f'{TAG}: Electricity Use screen battery (348x99 pictures; the app squeezes them into its box)',
      'Drawn from the patched HKMC_TAppEV3.apk. Screen colour behind is a stand-in.', tiles, 3, 1.3,
      os.path.join(OUT, f'mockup-{PP.VARIANT}-electricity-use.png'))
