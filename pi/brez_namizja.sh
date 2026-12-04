#!/bin/bash
# Hymer števec – zagon brez pogleda na Raspberry Pi OS:
# namesto mavrice, besedila in namizja se pokaže logo HYMERMOBIL, nato takoj števec.
#   cd ~/hymer/pi && bash brez_namizja.sh && sudo reboot
# Razveljavi: bash brez_namizja.sh --nazaj && sudo reboot
set -e
cd "$(dirname "$0")"
CFG=/boot/firmware/config.txt
CMD=/boot/firmware/cmdline.txt
TEMA=/usr/share/plymouth/themes/pix

if [ "$1" = "--nazaj" ]; then
  sudo sed -i '/^disable_splash=1/d' "$CFG"
  [ -f "$CMD.hymer" ] && sudo cp "$CMD.hymer" "$CMD"
  [ -f "$TEMA/splash.png.hymer" ] && sudo cp "$TEMA/splash.png.hymer" "$TEMA/splash.png"
  rm -f ~/.config/pcmanfm/default/desktop-items-0.conf ~/.config/wf-panel-pi.ini.hymer
  echo "Vrnjeno na privzeto. Ponovni zagon: sudo reboot"; exit 0
fi

echo "== 1/4 brez mavrice ob vklopu =="
grep -q '^disable_splash=1' "$CFG" || echo 'disable_splash=1' | sudo tee -a "$CFG" >/dev/null

echo "== 2/4 brez besedila med zagonom =="
[ -f "$CMD.hymer" ] || sudo cp "$CMD" "$CMD.hymer"
L=$(head -n1 "$CMD")
for w in quiet splash plymouth.ignore-serial-consoles logo.nologo vt.global_cursor_default=0 loglevel=3; do
  case " $L " in *" $w "*) ;; *) L="$L $w";; esac
done
echo "$L" | sudo tee "$CMD" >/dev/null

echo "== 3/4 logo HYMERMOBIL med zagonom =="
sudo raspi-config nonint do_boot_splash 0 || true
if [ -d "$TEMA" ]; then
  [ -f "$TEMA/splash.png.hymer" ] || sudo cp "$TEMA/splash.png" "$TEMA/splash.png.hymer" 2>/dev/null || true
  sudo cp splash.png "$TEMA/splash.png"
  sudo plymouth-set-default-theme --rebuild-initrd pix >/dev/null 2>&1 || true
fi

echo "== 4/4 črno namizje brez ikon, skrita vrstica =="
mkdir -p ~/.config/pcmanfm/default
cat > ~/.config/pcmanfm/default/desktop-items-0.conf <<EOF
[*]
wallpaper_mode=color
desktop_bg=#000000
desktop_fg=#000000
desktop_shadow=#000000
show_documents=0
show_trash=0
show_mounts=0
EOF
P=~/.config/wf-panel-pi.ini
[ -f "$P" ] && cp "$P" "$P.hymer"
grep -q '^autohide=' "$P" 2>/dev/null && sed -i 's/^autohide=.*/autohide=true/' "$P" || printf 'autohide=true\nautohide_duration=500\n' >> "$P"

echo "Končano. Ponovni zagon: sudo reboot"
