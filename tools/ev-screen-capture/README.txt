EV6 Electric Vehicle screen capture stick (read-only)

WHAT THIS DOES
Watches which app is on the screen while you open the Electric Vehicle
screen, then copies that app's files to this USB drive so its pictures can
be found on a PC. It installs nothing, changes nothing, sends no command to
the car, and saves no system log.

IN THE CAR
1. Park. Car on. Wait for the screen to finish starting.
2. Insert the drive in the data USB port.
3. Tap Yes on the NEMESIS prompt.
4. Right away, open the Electric Vehicle screen (the one with the car on
   the blue road) and stay on it.
5. Wait for the success message (about 2 to 3 minutes).
6. Remove the drive and bring it back to the PC.

IF IT SAYS IT FAILED
Bring the drive back anyway. The folder it wrote says what went wrong.

WHAT COMES BACK
A folder named ev-screen-capture-<date-time> holding:
  capture.log     what the script did, and which app was on screen when
  foreground.txt  the on-screen app lines, each time the screen changed
  report.txt      software version and the lists of system apps
  md5sums.txt     a checksum of every copied file
  apps/           the files of every app seen on screen (apk + odex)
