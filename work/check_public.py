#!/usr/bin/env python3
"""End-to-end check of a 2.0.0 package: run upstream's own install scripts on the PC, as the head unit would.

usage: [EV6_CALIPER=purple|green] python -P check_public.py

Needs WSL with qemu-user (binfmt) and, for the cross-check, gcc and libc6-dev. Two runs of upstream's
bin/lp-ev6gt and bin/lp-ev6ev, unchanged, under sh, from the unpacked package:
  1. ARM: the package's own bin/ev6patch (the static ARMv7 program the head unit runs), through qemu-user.
  2. PC: src/ev6patch.c from the package compiled for the PC and put in place of bin/ev6patch.
The two runs must write byte-identical apps (the shipped program behaves like its source). Inputs:
  - the captured HKMC_TAppEV3.apk (stock, md5 8deb19d1...),
  - the captured Launcher_WP3.apk. NOTE: that capture is the launcher patched by 1.0.0 (NEMESIS had it mounted),
    not stock. It has the same 128 entries, STORED, so it tests the swap; it is not a stock-file test.
Checks, on each patched app: every replaced entry = the package's file; every other entry (manifest, resources,
code, all other pictures) byte-identical to the input. Then draws the screens from the patched apps into a preview.
"""
import hashlib, io, os, shutil, subprocess, sys, zipfile
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import package_public as PP  # noqa: E402

CAP = os.environ.get('EV6_CAPTURE', os.path.join(ROOT, 'capture', 'apps'))   # your capture's apps/ folder (tools/ev-screen-capture)
EV_IN = os.path.join(CAP, 'HKMC_TAppEV3.apk')
LAUNCHER_IN = os.path.join(CAP, 'Launcher_WP3.apk')
EV_STOCK_MD5 = '8deb19d1cc93b453df6a1cd6e625fa4b'
WORK = os.path.join(ROOT, 'out-public')
TOOL = os.path.join(WORK, 'tool')
RUN = os.path.join(WORK, f'run-{PP.VARIANT}-arm')
RUN_PC = os.path.join(WORK, f'run-{PP.VARIANT}-pc')
PREVIEW = os.path.join(WORK, f'check-{PP.VARIANT}-v{PP.VER}.png')


def wsl(cmd):
    r = subprocess.run(['wsl.exe', '-e', 'sh', '-c', cmd], capture_output=True)
    dec = lambda b: b.replace(b'\0', b'').decode('utf-8', 'replace')
    return r.returncode, dec(r.stdout) + dec(r.stderr)


def wpath(p):
    return '/mnt/' + p[0].lower() + p[2:].replace('\\', '/')


def main():
    res = []
    add = lambda label, ok: (res.append((label, bool(ok))), print(('OK    ' if ok else 'FAIL  ') + label, flush=True))
    pkg = os.path.join(PP.DIST, PP.PKGNAME)
    if not os.path.isfile(pkg): raise SystemExit(f'{pkg} is missing: run work/package_public.py first')
    if hashlib.md5(open(EV_IN, 'rb').read()).hexdigest() != EV_STOCK_MD5:
        print(f'note: {EV_IN} is not the EV app this was first checked against (md5 {EV_STOCK_MD5}); checking it anyway', flush=True)
    P = zipfile.ZipFile(pkg)

    # 1. the PC test build of upstream's tool, from the package's own src/ev6patch.c
    os.makedirs(TOOL, exist_ok=True)
    open(os.path.join(TOOL, 'ev6patch.c'), 'wb').write(P.read('src/ev6patch.c'))
    rc, out = wsl(f'cd "{wpath(TOOL)}" && gcc -O2 -Wall -o ev6patch-pc ev6patch.c')
    if rc: raise SystemExit('could not compile src/ev6patch.c in WSL (needs gcc and libc6-dev):\n' + out)
    print('compiled src/ev6patch.c for the PC (test build; the package keeps upstream bin/ev6patch)', flush=True)

    # 2. unpack the package and run the two install scripts exactly as LivePatch would: once with the package's own
    #    ARM bin/ev6patch (qemu-user), once with the PC build of its source
    outs = {}
    for tag, rd in (('ARM', RUN), ('PC', RUN_PC)):
        shutil.rmtree(rd, ignore_errors=True); P.extractall(rd)
        if tag == 'PC': shutil.copy(os.path.join(TOOL, 'ev6patch-pc'), os.path.join(rd, 'bin', 'ev6patch'))
        for lp, src, dst in (('lp-ev6gt', LAUNCHER_IN, 'Launcher_WP3.out.apk'), ('lp-ev6ev', EV_IN, 'HKMC_TAppEV3.out.apk')):
            rc, out = wsl(f'cd "{wpath(rd)}" && sh bin/{lp} entries "{wpath(src)}" "{wpath(os.path.join(rd, dst))}"')
            print(f'--- {tag} {lp} (exit {rc}):\n' + out.strip(), flush=True)
            add(f'{tag}: {lp} exit 0', rc == 0)
            pth = os.path.join(rd, dst)
            outs[(tag, dst)] = open(pth, 'rb').read() if os.path.isfile(pth) else None
    for dst in ('Launcher_WP3.out.apk', 'HKMC_TAppEV3.out.apk'):
        a, b = outs[('ARM', dst)], outs[('PC', dst)]
        add(f'{dst}: ARM program and PC build of its source write identical files', a is not None and a == b)
    lo, eo = os.path.join(RUN, 'Launcher_WP3.out.apk'), os.path.join(RUN, 'HKMC_TAppEV3.out.apk')
    if not (os.path.isfile(lo) and os.path.isfile(eo)):
        raise SystemExit('an install script wrote no output; see above')

    # 3. every entry of each patched app
    def compare(src, dst, repl, label):
        a, b = zipfile.ZipFile(src), zipfile.ZipFile(dst)
        add(f'{label}: same entry names and order as the input', a.namelist() == b.namelist())
        bad_r = [n for n, data in repl.items() if b.read(n) != data]
        bad_o = [n for n in a.namelist() if n not in repl and a.read(n) != b.read(n)]
        add(f'{label}: {len(repl)} replaced entries = the package files ({len(bad_r)} differ)', not bad_r)
        add(f'{label}: the other {len(a.namelist()) - len(repl)} entries byte-identical to the input ({len(bad_o)} differ)', not bad_o)
        add(f'{label}: zip reads clean', b.testzip() is None)
    repl_l = {}
    for m, d in (('day', 'res/drawable-hdpi/'), ('night', 'res/drawable-night-hdpi/')):
        for f in [x for x in PP.WIDGET if x.startswith(f'files/{m}/')]:
            repl_l[d + f.split('/')[-1]] = P.read(f)
    compare(LAUNCHER_IN, lo, repl_l, 'launcher')
    evz = zipfile.ZipFile(EV_IN); have = set(evz.namelist())
    repl_e = {}
    for m, d in (('day', 'res/drawable-nodpi/'), ('night', 'res/drawable-night-nodpi/')):
        for n in PP.EV_CORE: repl_e[f'{d}{n}.webp'] = P.read(f'files/ev/{m}/{n}.webp')
    # optional body layers, mapped as lp-ev6ev maps them: day-only generic/suv/ce_sedan/sedan/1ttruck and night
    # suv/ce_sedan all get the hatch pictures of their theme, when this app holds them
    opt = []
    for d, m, bodies in (('res/drawable-nodpi/', 'day', ('', 'suv_', 'ce_sedan_', 'sedan_', '1ttruck_')),
                         ('res/drawable-night-nodpi/', 'night', ('suv_', 'ce_sedan_'))):
        for b in bodies:
            cov = f'ev_ic_battery_cover_{b[:-1]}' if b else 'ev_ic_battery_cover'
            for name, src in ((f'ev_ic_battery_bg_{b}nor', 'ev_ic_battery_bg_hatch_nor'),
                              (f'ev_ic_battery_bg_{b}war', 'ev_ic_battery_bg_hatch_war'), (cov, 'ev_ic_battery_cover_hatch')):
                e = f'{d}{name}.webp'
                if e in have: repl_e[e] = P.read(f'files/ev/{m}/{src}.webp'); opt.append(e)
    print(f'optional body layers in this EV app: {len(opt)}', flush=True)
    compare(EV_IN, eo, repl_e, 'EV app')

    # 4. screens drawn from the patched apps
    E = zipfile.ZipFile(eo); Lz = zipfile.ZipFile(lo)
    pic = lambda z, n: Image.open(io.BytesIO(z.read(n))).convert('RGBA')
    def ev_screen(d, body, cover, lv, ch=False, road=(52, 104, 210), bgc=(10, 10, 12)):
        s = Image.new('RGBA', (450, 255), bgc + (255,))
        ImageDraw.Draw(s).polygon([(0, 150), (450, 95), (450, 200), (0, 255)], fill=road + (255,))
        s.alpha_composite(pic(E, d + body)); s.alpha_composite(pic(E, d + lv), (105, 108))
        if ch: s.alpha_composite(pic(E, d + 'ev_etc_battery_charging.webp'), (105, 108))
        s.alpha_composite(pic(E, d + cover)); return s.convert('RGB')
    N, D = 'res/drawable-night-nodpi/', 'res/drawable-nodpi/'
    tiles = [('EV screen night, suv layers, 75%', ev_screen(N, 'ev_ic_battery_bg_suv_nor.webp', 'ev_ic_battery_cover_suv.webp', 'ev_etc_battery_05.webp')),
             ('EV screen night, charging 25%', ev_screen(N, 'ev_ic_battery_bg_suv_nor.webp', 'ev_ic_battery_cover_suv.webp', 'ev_etc_battery_15.webp', True)),
             ('EV screen night, low 10% (yellow slab)', ev_screen(N, 'ev_ic_battery_bg_suv_war.webp', 'ev_ic_battery_cover_suv.webp', 'ev_etc_battery_y_18.webp')),
             ('EV screen day, generic layers, 75%', ev_screen(D, 'ev_ic_battery_bg_nor.webp', 'ev_ic_battery_cover.webp', 'ev_etc_battery_05.webp', road=(120, 170, 230), bgc=(236, 238, 242))),
             ('EV screen day, charging 25%', ev_screen(D, 'ev_ic_battery_bg_nor.webp', 'ev_ic_battery_cover.webp', 'ev_etc_battery_15.webp', True, road=(120, 170, 230), bgc=(236, 238, 242))),
             ('Electricity Use bolt + level (night, 348x99)', None)]
    s = Image.new('RGBA', (348, 99), (10, 10, 12, 255)); s.alpha_composite(pic(E, N + 'ev_etc_battery_s_10.webp'))
    s.alpha_composite(pic(E, N + 'ev_etc_battery_s_charging.webp')); tiles[-1] = (tiles[-1][0], s.convert('RGB').resize((450, 128), Image.LANCZOS))
    for m, d, bg in (('night', 'res/drawable-night-hdpi/', (20, 23, 30, 255)), ('day', 'res/drawable-hdpi/', (235, 238, 242, 255))):
        for i, lab in ((15, '25% charging'), (20, '0%')):
            pre = '' if i < 16 else 'r_'
            w = Image.new('RGBA', (798, 318), bg); w.alpha_composite(pic(Lz, f'{d}home_etc_battery_{pre}{i:02d}.webp'))
            if 'charging' in lab: w.alpha_composite(pic(Lz, d + 'ev_etc_battery_s_charging.png'), (150, 121))
            tiles.append((f'home widget {m}, {lab}', w.convert('RGB').resize((450, 179), Image.LANCZOS)))
    pad = 12; cw = 450; rows = [tiles[k:k + 3] for k in range(0, len(tiles), 3)]
    H = sum(20 + max(t[1].size[1] for t in r) + pad for r in rows) + pad
    sheet = Image.new('RGB', (3 * cw + 4 * pad, H), (45, 45, 45)); dr = ImageDraw.Draw(sheet); y = pad
    for r in rows:
        for k, (lab, im) in enumerate(r):
            x = pad + k * (cw + pad); dr.text((x, y), lab, fill=(255, 255, 0)); sheet.paste(im, (x, y + 16))
        y += 20 + max(t[1].size[1] for t in r) + pad
    sheet.save(PREVIEW); print('preview:', PREVIEW, flush=True)
    print('RESULT:', 'all checks OK' if all(ok for _l, ok in res) else 'FAILED', flush=True)
    sys.exit(0 if all(ok for _l, ok in res) else 1)


if __name__ == '__main__':
    main()
