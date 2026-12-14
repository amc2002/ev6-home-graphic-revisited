#!/bin/sh
# Build the two NEMESIS packages (green = main, purple = special) from this repo.
#   EVAPK=/path/to/your/HKMC_TAppEV3.apk sh build.sh
# Needs Python 3 with Pillow, numpy and scipy as "python", curl, and your own copy of the car's
# /system/app/HKMC_TAppEV3.apk (capture it with tools/ev-screen-capture). That file is only READ, for picture sizes,
# colours and fill levels; nothing from it goes into the packages.
# Upstream files (COPO-Greg/ev6-gt-home-graphic, MIT) are downloaded here, checked by sha256, and not kept in git.
set -e
cd "$(dirname "$0")"

UPSTREAM=https://raw.githubusercontent.com/COPO-Greg/ev6-gt-home-graphic/d3f55dada1cb669022e4bdc89d40a7df41fd5093
RELEASES=https://github.com/COPO-Greg/ev6-gt-home-graphic/releases/download
[ -n "$EVAPK" ] && [ -f "$EVAPK" ] || { echo "Set EVAPK to your captured HKMC_TAppEV3.apk (see tools/ev-screen-capture)."; exit 1; }

fetch() {   # fetch <url> <file> <sha256>
  if [ ! -f "$2" ] || ! python -P -c "import hashlib,sys; sys.exit(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()!=sys.argv[2])" "$2" "$3"; then
    echo "  downloading $2"; mkdir -p "$(dirname "$2")"; curl -fsSL "$1" -o "$2"
  fi
  python -P -c "import hashlib,sys; sys.exit(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()!=sys.argv[2])" "$2" "$3" \
    || { echo "  FAIL: $2 is not the expected file (sha256)"; exit 1; }
}

echo "[1/4] upstream files (sha256 checked)"
fetch "$UPSTREAM/frames.py" upstream/frames.py e291dc0bdd7e4defee6fd7bbc2a3ca8f93300710c67248e0a678299b2a5fd2b9
fetch "$UPSTREAM/gen_d1_try3.jpg" upstream/gen_d1_try3.jpg 40de5bbc80ba7a36f9b076df9b3a65b99eb605efbc60e7f36fbdc2c074678b75
fetch "$RELEASES/v1.3.0/ev6-gt-graphic-v1.3.0.zip" upstream-release/ev6-gt-graphic-v1.3.0.zip 270a136a799de71f27f451c509c73ba4d6dc7495c6c484d273ff97ddf10564df
fetch "$RELEASES/v1.4.1/ev6-gt-graphic-v1.4.1.zip" upstream-release/ev6-gt-graphic-v1.4.1.zip b95c17bee89124bc3c1d79583c32da5995e4f80c742c44148b6cd1d6d2f5c404
cp LICENSE-upstream.txt upstream-release/LICENSE-01794be.txt
rm -rf upstream-release/pkg
python -P -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" upstream-release/ev6-gt-graphic-v1.3.0.zip upstream-release/pkg

for CAL in green purple; do
  echo "[2/4 $CAL] home-widget frames (takes a few minutes)"
  EV6_CALIPER=$CAL EV6_OUT=out-pub-$CAL EV6_DIMSET=strong python -P work/build_black.py all > out-build-$CAL.log
  echo "[3/4 $CAL] EV app pictures"
  EV6_CALIPER=$CAL python -P work/build_evmain.py "$EVAPK" out-evpub-$CAL >> out-build-$CAL.log
  echo "[4/4 $CAL] packaging"
  EV6_CALIPER=$CAL python -P work/package_public.py
done
echo "done: $(pwd)/dist"
