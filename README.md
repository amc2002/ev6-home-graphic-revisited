# EV6 Home Graphic, Revisited

A black EV6 GT for the EV home-screen widget and the Electric Vehicle screens of the Kia head unit, as a
[NEMESIS](https://github.com/xwtk/hmg_nemesis) package. Two packages:

| Package | Id | Calipers |
|---|---|---|
| EV6 GT Home Graphic (Black) | `ev6.gt.graphic.black` | neon green |
| EV6 GT Home Graphic (Black, Purple Calipers) | `ev6.gt.graphic.black.purple` | purple |

Install one or the other: each refuses to install while the other is installed.

Based on [COPO-Greg/ev6-gt-home-graphic](https://github.com/COPO-Greg/ev6-gt-home-graphic) (MIT): its car art,
frame code and patching tool. This is an unofficial fan project, not affiliated with or endorsed by Kia or Hyundai.
Kia and EV6 are trademarks of their owners. Use it at your own risk.

![Home widget, night, at 25, 20, 15, 10, 5 and 0 percent](docs/preview-night.png)

## What it changes

- **Home widget, night:** black car. Above 20%: plain car over the cyan battery. 20% and 15%: amber outline. 10% to
  0%: red outline, the car dimmer as charge drops, red underglow at 5% and 0%. Rear light bar and indicators stay red.
- **Home widget, day:** the upstream day art, with the package's caliper color, and the wheels, inner fender wells
  and shadow under the car taken from the night car.
- **Electric Vehicle screen and Electricity Use screen, night and day:** the black car with the battery in its floor,
  in the app's own cyan, yellow and red.
- **Range box and charging bolt** are drawn for this project.

## No Kia files

The packages hold pictures only. On install, upstream's `bin/ev6patch` (unchanged) copies your car's own
`Launcher_WP3.apk` and `HKMC_TAppEV3.apk` on the head unit and swaps the pictures in. It checks every entry first:
a launcher without the widget entries makes the install fail with the unit left stock; an EV app without its entries
is left alone (that part is optional) while the widget still installs. Nothing is written to /system.

No picture in the packages is taken from Kia's apps. The Range box and the charging bolt in upstream's frames are
crops of the stock pictures, so both are drawn from scratch here (`work/own_art.py`).

## Install (NEMESIS 1.17.2 or later)

1. From the release, unzip ONE `...-install-stick-v2.0.1.zip` to the root of a USB stick (`NEMESIS.data` and
   `packages/`). If the other package, or upstream's `ev6.gt.graphic`, is installed, uninstall it first.
2. Insert the stick in the car and confirm the install in NEMESIS Manager.
3. Restart the head unit.
4. Delete `NEMESIS.data` from the stick, or NEMESIS asks to install on every insertion.

Uninstall: NEMESIS Manager > Package Manager > the package > Uninstall (or `nemesis uninstall <id>`), then restart.
The stock widget and EV screens come back.

Tested on one car (NEMESIS 1.17.3). Other head units or firmware may differ.

## Pictures

All drawn from the apps the package produces when installed with its own `bin/ev6patch`; only the colors behind them
(screen, road band) are stand-ins.

![Home widget, night](docs/2.0.1-green-widget-night.png)

![Home widget, day](docs/2.0.1-green-widget-day.png)

![Electric Vehicle screen, night](docs/2.0.1-green-evscreen-night.png)

![Electric Vehicle screen, day](docs/2.0.1-green-evscreen-day.png)

![Electricity Use screen](docs/2.0.1-green-electricity-use.png)

![Purple calipers, home widget, night](docs/2.0.1-purple-widget-night.png)

## Build

Needs Python 3 with Pillow, numpy and scipy, curl, and your own copy of the car's `/system/app/HKMC_TAppEV3.apk`
(make it with `tools/ev-screen-capture`, a read-only NEMESIS run stick). That file is only read, for picture sizes,
colors and fill levels; nothing from it goes into the packages. From Git Bash or any `sh`:

```sh
EVAPK=/path/to/HKMC_TAppEV3.apk sh build.sh
```

`build.sh` downloads upstream's frame code and two release zips (checked by sha256, not kept in git), builds both
packages into `dist/`, and checks them while packaging. Each version's pictures are pinned: a different picture
under the same version is refused, because NEMESIS caches a patched app by package version.

Optional end-to-end check (WSL with qemu-user, gcc and libc6-dev): runs upstream's install scripts with the package's
own ARM `bin/ev6patch`, and with a PC build of its source, on your captured apps, then draws every screen.

```sh
EV6_CAPTURE=/path/to/capture/apps EV6_CALIPER=green python -P work/check_public.py
EV6_CAPTURE=/path/to/capture/apps EV6_CALIPER=green python -P work/mockups_public.py <folder>
```

## License

This repository: MIT (`LICENSE`). Upstream's files and the packages' `bin/` and `src/`: MIT, Copyright (c) 2026
COPO-Greg (`LICENSE-upstream.txt`, also inside each package).
