#!/bin/bash
# Positron boot animation: plays once at power-on, then hands over to KlipperScreen.
#   bash ~/printer_data/config/positron_splash/posiboot.sh         install
#   bash ~/printer_data/config/positron_splash/posiboot.sh undo    remove
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
L=/usr/local/lib/positron-boot
S=/etc/systemd/system
R=/etc/initramfs-tools
B=/boot/firmware; [ -f "$B/cmdline.txt" ] || B=/boot

old_bits() {
  sudo rm -f $S/{KlipperScreen,plymouth-quit,plymouth-quit-wait,getty@tty1}.service.d/positron-full.conf $S/KlipperScreen.service.d/after-splash.conf
  sudo sed -i '/^# positron boot screen$/,+1d' $R/modules
}
set_cmdline() {   # $1 = new line; refuses to write anything that lost root=
  case "$1" in *root=*) ;; *) echo "STOPPED: boot settings looked wrong, left alone."; exit 1;; esac
  echo "$1" | sudo tee "$B/cmdline.txt" >/dev/null
}

if [ "$1" = undo ]; then
  sudo systemctl disable posifb.service 2>/dev/null || true
  old_bits
  sudo rm -rf $L $S/posifb.service $S/KlipperScreen.service.d/positron.conf $R/hooks/positron $R/scripts/init-top/positron
  C=$(head -n1 "$B/cmdline.txt")
  for o in loglevel=1 logo.nologo vt.global_cursor_default=0; do C=$(echo " $C " | sed "s/ $o / /g; s/^ *//; s/ *$//"); done
  set_cmdline "$(echo "$C" | sed 's/console=tty3/console=tty1/')"
  sudo sed -i '/^disable_splash=1$/d' "$B/config.txt"
  sudo systemctl daemon-reload
  sudo update-initramfs -u -k all
  echo "DONE. Original boot screen is back. Reboot:  sudo reboot"; exit 0
fi

X=$(sed -n 's/.*"KS_XCLIENT=\([^"]*\)".*/\1/p' $S/KlipperScreen.service | head -n1)
case "$X" in /*screen.py*) ;; *) echo "STOPPED, nothing changed: KlipperScreen was not found, or it is set up differently than usual."; exit 1;; esac
IFS=, read -r W H < /sys/class/graphics/fb0/virtual_size
[ "$W" -ge 200 ] && [ "$H" -ge 200 ] || { echo "STOPPED, nothing changed: couldn't read the screen size."; exit 1; }

echo "== 1/6 Installing build tools"
sudo apt-get update -qq || true
sudo apt-get install -y gcc libc6-dev libx11-dev initramfs-tools python3-numpy python3-pil python3-cairosvg python3-cairocffi

echo "== 2/6 Building the player"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
gcc -O2 -static -o "$TMP/posifb" "$DIR/posifb.c"
gcc -O2 -o "$TMP/posix11" "$DIR/posix11.c" -lX11

if [ -f $L/anim.posi ] && [ "$(od -An -tu4 -j4 -N8 $L/anim.posi | xargs)" = "$W $H" ]; then
  echo "== 3/6 Reusing the animation already drawn at ${W}x${H}"
  cp $L/anim.posi "$TMP/anim.posi"
else
  echo "== 3/6 Drawing the animation at ${W}x${H} (a few minutes)"
  python3 "$DIR/make_boot.py" "$W" "$H" "$TMP/unused.gif" "$TMP/frames" 1
  python3 "$DIR/pack.py" "$TMP/frames" "$TMP/anim.posi" 40
fi
[ -s "$TMP/anim.posi" ]

echo "== 4/6 Installing it"
old_bits
OLD=no; [ -d /usr/share/plymouth/themes/positron ] && OLD=yes   # an early version of this boot screen
sudo rm -rf $L /usr/share/plymouth/themes/positron; sudo mkdir -p $L
sudo install -m 755 "$TMP/posifb" "$TMP/posix11" $L/
sudo install -m 644 "$TMP/anim.posi" $L/
{ echo vc4; awk '{print $1}' /proc/modules | grep -E '^(i2c_brcmstb|i2c_bcm2835|pwm_bcm2835|panel.*|rpi_panel.*|tc358.*|.*backlight.*|.*regulator.*)$' || true; } | sudo tee $L/modules >/dev/null
sudo tee $L/start >/dev/null <<U
#!/bin/sh
{ cat /run/positron.log; $L/posix11 $L/anim.posi 90; } >"\$HOME/printer_data/logs/positron_boot.log" 2>&1 &
exec "\$@"
U
sudo tee $R/hooks/positron >/dev/null <<U
#!/bin/sh
case "\$1" in prereqs) echo; exit 0;; esac
. /usr/share/initramfs-tools/hook-functions
[ -f $L/posifb ] || exit 0
mkdir -p "\$DESTDIR/usr/lib/positron"
cp $L/posifb $L/anim.posi "\$DESTDIR/usr/lib/positron/"
for m in \$(cat $L/modules); do force_load "\$m"; done
exit 0
U
sudo tee $R/scripts/init-top/positron >/dev/null <<'U'
#!/bin/sh
case "$1" in prereqs) echo; exit 0;; esac
/usr/lib/positron/posifb /usr/lib/positron/anim.posi 60 </dev/null >/dev/null 2>&1 &
exit 0
U
sudo tee $S/posifb.service >/dev/null <<U
[Unit]
Description=Positron boot animation
DefaultDependencies=no
Conflicts=shutdown.target
Before=shutdown.target

[Service]
ExecStart=$L/posifb $L/anim.posi 60

[Install]
WantedBy=sysinit.target
U
sudo mkdir -p $S/KlipperScreen.service.d
sudo tee $S/KlipperScreen.service.d/positron.conf >/dev/null <<U
[Service]
Environment="KS_XCLIENT=$L/start $X -- -background none"
U
sudo chmod 755 $L/start $R/hooks/positron $R/scripts/init-top/positron
sudo systemctl daemon-reload
sudo systemctl enable posifb.service

echo "== 5/6 Hiding boot text"
sudo cp -n "$B/cmdline.txt" "$B/cmdline.txt.before-positron" || true
sudo cp -n "$B/config.txt" "$B/config.txt.before-positron" || true
C=$(head -n1 "$B/cmdline.txt" | tr -d '\r' | sed 's/console=tty1/console=tty3/')
for o in splash plymouth.ignore-serial-consoles; do C=$(echo " $C " | sed "s/ $o / /g; s/^ *//; s/ *$//"); done
for o in quiet loglevel=1 logo.nologo vt.global_cursor_default=0; do case " $C " in *" $o "*) ;; *) C="$C $o";; esac; done
set_cmdline "$C"
grep -q '^disable_splash=1' "$B/config.txt" || echo 'disable_splash=1' | sudo tee -a "$B/config.txt" >/dev/null

echo "== 6/6 Rebuilding the boot image (1-3 min)"
if [ $OLD = yes ]; then sudo apt-get purge -y plymouth python3-tk >/dev/null 2>&1 || true; fi
sudo update-initramfs -u -k all
if sudo lsinitramfs "/boot/initrd.img-$(uname -r)" 2>/dev/null | grep -q positron/anim.posi; then echo "Boot image check: OK"; else echo "Boot image check: animation NOT in it (safe to reboot; it will just start later)"; fi
grep -qE '^(auto_initramfs=1|initramfs )' "$B/config.txt" || echo "Note: this Pi doesn't load a boot image (safe to reboot; the animation will just start later)"
echo
echo "DONE. Reboot to see it:  sudo reboot"
echo "To undo: bash $DIR/posiboot.sh undo"
