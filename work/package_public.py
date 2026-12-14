#!/usr/bin/env python3
"""Package 2.0.0, the public package: purple or green calipers, no Kia files and no stock pixels.

usage: [EV6_CALIPER=green|purple] python -P package_public.py   (green = the main package)

Built on COPO-Greg/ev6-gt-home-graphic release v1.4.1 (MIT since commit 01794be). Its package zip is copied entry by
entry (same order, ZipInfo: date, mode, compression): bin/ and src/ stay upstream bytes; NEMESIS.data, README.txt and
all 348 files/ entries are ours; LICENSE-upstream.txt (the upstream MIT notice) is added at the end.
  - Home widget (bin/lp-ev6gt): files/day, files/night = work/build_black.py all, with EV6_OWNART=1.
  - EV app (bin/lp-ev6ev, [patch.2], optional): files/ev/day, files/ev/night = work/build_evmain.py, EV6_OWNART=1.
The patching happens on the head unit: upstream's bin/ev6patch swaps these pictures into the unit's OWN
Launcher_WP3.apk and HKMC_TAppEV3.apk. Unlike 1.1.0 to 1.2.0, no Kia app is carried in the package.
Stops (SystemExit, with the reason) if any check fails; see check_package().
"""
import hashlib, io, os, re, sys, zipfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import own_art as OA  # noqa: E402

UPZIP = os.path.join(ROOT, 'upstream-release', 'ev6-gt-graphic-v1.4.1.zip')
UPZIP_SHA256 = 'b95c17bee89124bc3c1d79583c32da5995e4f80c742c44148b6cd1d6d2f5c404'
UPLICENSE = os.path.join(ROOT, 'upstream-release', 'LICENSE-01794be.txt')
UPLICENSE_SHA256 = '8da1a0d9e58ad1cc6117357ec1f841f8ffa5915e66fa33f6a220330808893ebc'
DIST = os.path.join(ROOT, 'dist')
VER = '2.0.1'
# 2.0.0: the main package has the EV6 GT's neon green calipers; purple is the special version (design note 2026-12-14:
# "switch the main package to green calipers. Then make a special -purple version"). 1.0.0 to 1.2.0 had it the other
# way round (purple = ev6.gt.graphic.black), so green 2.0.0 replaces an installed purple 1.x in place.
VARIANTS = {
    'green': dict(id='ev6.gt.graphic.black', name='EV6 GT Home Graphic (Black)', other='ev6.gt.graphic.black.purple',
                  colour='neon green', file='ev6-gt-graphic-black', out='out-pub-green', ev='out-evpub-green',
                  payload='ed69f455fecd3ebf68becb4495472b2bef33f28e77383b6f66a8ebb1d7795bd3'),   # 2.0.0: f33a6591...
    'purple': dict(id='ev6.gt.graphic.black.purple', name='EV6 GT Home Graphic (Black, Purple Calipers)',
                   other='ev6.gt.graphic.black', colour='purple', file='ev6-gt-graphic-black-purple', out='out-pub-purple',
                   ev='out-evpub-purple',
                   payload='d803ce763c78cc791f22db81fc8f85916b317f882561f8ded918c9b95704d13a'),   # 2.0.0: 3f94b715...
}
VARIANT = os.environ.get('EV6_CALIPER', 'green')
V = VARIANTS[VARIANT]
# What ships as VER (sha256 over the 348 files/ entries, names included). LivePatch caches a target's output by
# package version + tool md5, not by the files the tool swaps in, so a changed payload needs a new VER. None = not
# pinned yet: the package is written and marked UNPINNED; pin before it goes on any car.
# 2.0.1 (2026-12-14, design note: "close enough. Ship it all."): day widget wheels, inner fender wells and under-car shadow
# taken from the reference (the night car with the approved wheel fix, as on the EV screen). 2.0.0 was pinned 2026-12-14 (design note: "yes"), after a review of the mockups ("All the mockups look good") and spoiler
# shadow option C.
PAYLOAD_SHA256 = V['payload']
PKGNAME = f"{V['file']}-v{VER}.zip"
STICKNAME = f"{V['file']}-install-stick-v{VER}.zip"
STICKDIR = f"usb-stick-{V['file']}-v{VER}"

NEMESIS_DATA = f"""[nemesis]
version=1.2
id={V['id']}
name={V['name']}
type=application
package-version={VER}
short-desc="Black 2023 Kia EV6 GT for the EV home widget and EV screens."
detailed-desc="Black EV6 GT, {V['colour']} calipers. Home widget: amber outline at 20-15%, red at 10-0%, dimmer as charge drops, red underglow at 5% and 0%. EV screens: black EV6, battery in the floor. Based on COPO-Greg ev6-gt-home-graphic (MIT)."
changelog="2.0.1: day widget wheels and shadow match the EV screen"
os=any
models=any
depends=usb-handler@>=1.17.2,!{V['other']}

[patch.1]
target=/system/*/Launcher_WP3.apk
engine=exec
tool=bin/lp-ev6gt
args=entries

[patch.2]
target=/system/*/HKMC_TAppEV3.apk
engine=exec
tool=bin/lp-ev6ev
args=entries
stop=com.hkmc.daudio.app.ev3
optional=1
"""

README = f"""{V['name']} {VER} - NEMESIS package {V['id']} (NEMESIS 1.17.2+, LivePatch).
A black 2023 Kia EV6 GT with {V['colour']} calipers on the EV home widget (Launcher_WP3.apk) and the Electric Vehicle
app screens (HKMC_TAppEV3.apk). Based on COPO-Greg/ev6-gt-home-graphic v1.4.1 (MIT; see LICENSE-upstream.txt).
Home widget, night theme: black car. Look by charge level (frame i = (20-i)*5%):
  above 20%: normal (cyan slab) | 20%, 15%: amber outline | 10%, 5%, 0%: red outline;
  outline stronger and car dimmer as charge drops; red underglow at 5% and 0%.
  Rear light bar and indicators stay red; tailgate chrome strip stays silver.
Home widget, day theme: upstream art with {V['colour']} calipers; wheels, inner fender wells and the shadow under
  the car as on the night car (as on the EV screens).
EV app screens (main battery view and Electricity Use), day and night: the black EV6 with the battery in its floor.
Range box and charging bolt are drawn for this package (no stock pictures are included).
Cannot be installed together with {V['other']} (the other caliper colour): uninstall that one first.
How it installs: bin/ev6patch (upstream v1.4.1, unchanged) copies the unit's own APK and swaps in the pictures in
files/. It checks every entry first and refuses an APK that lacks them; for the EV app ([patch.2], optional) the
screen then stays stock and the home widget still installs. Nothing is written to /system.
Uninstall: Manager > Package Manager > {V['name']} > Uninstall, or: nemesis uninstall {V['id']} ; reboot.
"""

# The replacement lists, built the same way as upstream's bin/lp-ev6gt and bin/lp-ev6ev (v1.4.1).
WIDGET = [f'files/{m}/ev_etc_battery_s_charging.png' for m in ('day', 'night')] + \
         [f'files/{m}/home_etc_battery_{p}{i:02d}.webp' for m in ('day', 'night') for p in ('', 'y_', 'r_') for i in range(21)]
EV_CORE = ['ev_ic_battery_bg_hatch_nor', 'ev_ic_battery_bg_hatch_war', 'ev_ic_battery_cover_hatch',
           'ev_etc_battery_charging', 'ev_etc_battery_s_charging'] + \
          [f'ev_etc_battery_{p}{i:02d}' for p in ('', 'y_', 'r_', 's_', 's_r_') for i in range(21)]
EV = [f'files/ev/{m}/{n}.webp' for m in ('day', 'night') for n in EV_CORE]


def fail(msg):
    raise SystemExit(f'package_public: {msg}')


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def check_meta():
    """NEMESIS limits: short-desc and changelog <= 64 chars, detailed-desc <= 256, id rules (05-Packages.md)."""
    kv = dict(l.split('=', 1) for l in NEMESIS_DATA.split('[patch.1]')[0].splitlines() if '=' in l)
    val = lambda k: kv[k].strip().strip('"')
    for k, m in {'short-desc': 64, 'changelog': 64, 'detailed-desc': 256}.items():
        n = len(val(k)); print(f'{k}: {n}/{m} chars', flush=True)
        if n > m: fail(f'{k} is {n} characters, NEMESIS allows {m}')
    i = val('id')
    if not (re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9._-]{0,63}', i) and '..' not in i): fail(f'invalid id {i}')


def our_files():
    """name -> bytes for the 348 files/ entries, read from the two build folders."""
    src = {}
    for n in WIDGET + EV:
        base = os.path.join(ROOT, V['ev'] if n.startswith('files/ev/') else V['out'])
        p = os.path.join(base, *n.split('/'))
        if not os.path.isfile(p) or os.path.getsize(p) == 0:
            fail(f'{p} is missing or empty (build with EV6_OWNART=1: work/build_black.py all, work/build_evmain.py)')
        src[n] = open(p, 'rb').read()
    return src


def payload_sha(files):
    h = hashlib.sha256()
    for n in sorted(files): h.update(n.encode() + b'\0' + files[n])
    return h.hexdigest()


def check_package(pkg_path, up, files):
    """Every check on the written package. Returns a list of (label, ok)."""
    p = zipfile.ZipFile(pkg_path); res = []
    add = lambda label, ok: res.append((label, bool(ok)))
    add('testzip clean', p.testzip() is None)
    upn = [i.filename for i in up.infolist()]
    add('entry order = upstream v1.4.1, then LICENSE-upstream.txt', [i.filename for i in p.infolist()] == upn + ['LICENSE-upstream.txt'])
    add('bin/ and src/ = upstream v1.4.1 bytes', all(p.read(n) == up.read(n) for n in upn if n.startswith(('bin/', 'src/'))))
    add('modes and compression = upstream', all(a.external_attr == b.external_attr and a.compress_type == b.compress_type
                                                for a, b in zip(p.infolist(), up.infolist())))
    fl = [n for n in p.namelist() if n.startswith('files/')]
    add('348 files/ entries, exactly the names lp-ev6gt and lp-ev6ev pass', sorted(fl) == sorted(WIDGET + EV))
    add('every files/ entry = our build output', all(p.read(n) == files[n] for n in fl))
    up_hashes = {sha256(up.read(n)) for n in upn if n.startswith('files/')}
    left = [n for n in fl if sha256(p.read(n)) in up_hashes]
    add(f'no upstream picture left in files/ ({len(left)} found)', not left)
    add('no app or dex file in the package', not [n for n in p.namelist() if n.lower().endswith(('.apk', '.odex', '.dex', '.jar'))])
    add('LICENSE-upstream.txt = upstream MIT notice', p.read('LICENSE-upstream.txt') == open(UPLICENSE, 'rb').read())
    ok_fmt = ok_box = True
    for n in [x for x in WIDGET if x.endswith('.webp')]:
        raw = p.read(n); im = Image.open(io.BytesIO(raw))
        ok_fmt &= raw[12:16] == b'VP8L' and im.size == (798, 318) and im.mode == 'RGBA'
        mode = n.split('/')[1]; a = np.array(im.convert('RGBA')).astype(int); b = np.array(OA.range_box(mode)).astype(int)
        solid = b[..., 3] == 255
        ok_box &= int(np.abs(a[solid] - b[solid]).max()) <= 1
    add('widget frames: lossless VP8L 798x318 RGBA', ok_fmt)
    add('widget frames: Range box = the drawn box (no stock box)', ok_box)
    drawn = np.array(OA.bolt(*OA.BOLT_PNG)).astype(int)
    for m in ('day', 'night'):
        got = np.array(Image.open(io.BytesIO(p.read(f'files/{m}/ev_etc_battery_s_charging.png'))).convert('RGBA')).astype(int)
        add(f'widget bolt ({m}) = the drawn bolt', got.shape == drawn.shape and int(np.abs(got - drawn).max()) == 0)
    body = ('ev_ic_battery_bg_hatch_nor', 'ev_ic_battery_bg_hatch_war')
    add('EV day pictures = night, except the 2 body pictures (no far-side tyres in day)',
        all((p.read(f'files/ev/day/{n}.webp') == p.read(f'files/ev/night/{n}.webp')) != (n in body) for n in EV_CORE))
    return res


def main():
    for path, want in ((UPZIP, UPZIP_SHA256), (UPLICENSE, UPLICENSE_SHA256)):
        if not os.path.isfile(path): fail(f'{path} is missing (see README: Build)')
        if sha256(open(path, 'rb').read()) != want: fail(f'{path} is not the expected file (sha256 differs)')
    check_meta()
    files = our_files()
    ps = payload_sha(files)
    print(f'payload sha256 {ps}', flush=True)
    if PAYLOAD_SHA256 and ps != PAYLOAD_SHA256:
        fail(f'the 348 files/ entries are not the ones that ship as {VER}. If the change is meant: new VER and pin.')
    up = zipfile.ZipFile(UPZIP)
    os.makedirs(DIST, exist_ok=True)
    out_path = os.path.join(DIST, PKGNAME)
    with zipfile.ZipFile(out_path, 'w') as z:
        for info in up.infolist():
            n = info.filename
            if n == 'NEMESIS.data': data = NEMESIS_DATA.encode()
            elif n == 'README.txt': data = README.encode()
            elif n.startswith('files/'):
                if n not in files: fail(f'upstream entry {n} has no replacement')
                data = files[n]
            else: data = up.read(n)
            zi = zipfile.ZipInfo(n, date_time=info.date_time)
            zi.compress_type = info.compress_type; zi.external_attr = info.external_attr; zi.create_system = info.create_system
            z.writestr(zi, data)
        ref = up.getinfo('README.txt')
        zi = zipfile.ZipInfo('LICENSE-upstream.txt', date_time=ref.date_time)
        zi.compress_type = ref.compress_type; zi.external_attr = ref.external_attr; zi.create_system = ref.create_system
        z.writestr(zi, open(UPLICENSE, 'rb').read())
    res = check_package(out_path, up, files)
    for label, ok in res: print(('OK    ' if ok else 'FAIL  ') + label, flush=True)
    if not all(ok for _l, ok in res):
        os.remove(out_path); fail('a check failed; the package was removed')

    stick_data = f"[nemesis]\nversion=1.0\ntype=install\npath=packages/{PKGNAME}\n"
    stick_zip = os.path.join(DIST, STICKNAME)
    with zipfile.ZipFile(stick_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('NEMESIS.data', stick_data)
        z.write(out_path, f'packages/{PKGNAME}', compress_type=zipfile.ZIP_STORED)
    sd = os.path.join(DIST, STICKDIR); os.makedirs(os.path.join(sd, 'packages'), exist_ok=True)
    open(os.path.join(sd, 'NEMESIS.data'), 'w', newline='\n').write(stick_data)
    open(os.path.join(sd, 'packages', PKGNAME), 'wb').write(open(out_path, 'rb').read())
    md5 = hashlib.md5(open(out_path, 'rb').read()).hexdigest()
    print(f'package {out_path}\n  {os.path.getsize(out_path)} bytes, md5 {md5}' + ('' if PAYLOAD_SHA256 else '  (UNPINNED)'))
    print(f'stick zip {stick_zip}\nstick folder {sd}\nRESULT: all checks OK', flush=True)


if __name__ == '__main__':
    main()
