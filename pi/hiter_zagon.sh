#!/bin/bash
# Hymer števec – hiter zagon: aplikacija naravnost na zaslon, brez namizja.
#   bash ~/cockpit/hiter_zagon.sh            vklopi, nato: sudo reboot
#   bash ~/cockpit/hiter_zagon.sh --nazaj    vrne zagon z namizjem, nato: sudo reboot
# Varovalka: če se aplikacija trikrat zapored ne zažene ali je izbran števec v brskalniku
# (bash izberi_stevec.sh brskalnik), se zažene namizje kot prej.
set -e
UPORABNIK="$(id -un)"
CILJ="$HOME/cockpit"
ENOTA=/etc/systemd/system/hymer-stevec.service
MOST=/etc/systemd/system/hymer-bridge.service
ODVEC="NetworkManager-wait-online.service cups.service rpcbind.service nfs-blkmap.service e2scrub_reap.service rpi-eeprom-update.service"
if [ "$UPORABNIK" = "root" ]; then echo "Poženi brez sudo:  bash hiter_zagon.sh"; exit 1; fi

eeprom() {   # eeprom KLJUČ=VREDNOST ... (zapiše se ob naslednjem zagonu)
  TMP=$(mktemp); sudo rpi-eeprom-config > "$TMP"; cp "$TMP" "$TMP.prej"
  for par in "$@"; do sed -i "/^${par%%=*}=/d" "$TMP"; echo "$par" >> "$TMP"; done
  cmp -s "$TMP" "$TMP.prej" || sudo rpi-eeprom-config --apply "$TMP" || echo "  ! zagonski program ni bil spremenjen"
  rm -f "$TMP" "$TMP.prej"
}

if [ "$1" = "--initramfs" ]; then      # zagon brez začetnega pomnilniškega diska (okoli 1 s); nazaj: --nazaj
  grep -q '^root=PARTUUID=\|[ ]root=PARTUUID=' /boot/firmware/cmdline.txt || { echo "Korenski disk ni podan s PARTUUID – tega ne spreminjam."; exit 1; }
  [ -f /boot/firmware/config.txt.hymer-hitro ] || sudo cp /boot/firmware/config.txt /boot/firmware/config.txt.hymer-hitro
  sudo sed -i 's/^auto_initramfs=1/auto_initramfs=0/' /boot/firmware/config.txt
  # brez začetnega diska se grafični gonilnik naloži šele po 3 s – naloži ga zgodaj
  printf 'i2c_brcmstb\nvc4\n' | sudo tee /etc/modules-load.d/hymer-grafika.conf >/dev/null
  # brez iskanja dodatnih plošč (HAT) in ventilatorja PoE – jih ni
  for v in force_eeprom_read=0 disable_poe_fan=1; do grep -q "^$v" /boot/firmware/config.txt || echo "$v" | sudo tee -a /boot/firmware/config.txt >/dev/null; done
  echo "Izklopljeno. Ponovni zagon: sudo reboot"
  echo "Če se Pi ne zažene: kartico daj v računalnik in v datoteki config.txt vrni auto_initramfs=1 (kartice NE formatiraj)."; exit 0
fi

if [ "$1" = "--nazaj" ]; then
  sudo systemctl disable hymer-stevec.service 2>/dev/null || true
  sudo systemctl set-default graphical.target
  sudo systemctl unmask getty@tty1.service >/dev/null 2>&1 || true
  sudo rm -f /etc/cloud/cloud-init.disabled
  sudo rm -f /etc/modules-load.d/hymer-grafika.conf
  [ -f /boot/firmware/cmdline.txt.hymer-hitro ] && sudo cp /boot/firmware/cmdline.txt.hymer-hitro /boot/firmware/cmdline.txt
  for s in $ODVEC; do sudo systemctl enable "$s" 2>/dev/null || true; done
  sudo sed -i 's/^After=local-fs.target$/After=network.target/' "$MOST" 2>/dev/null || true
  sudo systemctl daemon-reload
  eeprom NET_INSTALL_AT_POWER_ON=1 NET_INSTALL_ENABLED=1 BOOT_UART=1
  sudo sed -i 's/^camera_auto_detect=0/camera_auto_detect=1/; s/^display_auto_detect=0/display_auto_detect=1/; s/^auto_initramfs=0/auto_initramfs=1/; /^force_eeprom_read=0/d; /^disable_poe_fan=1/d; s/^max_framebuffers=0/max_framebuffers=2/' /boot/firmware/config.txt
  echo "Vrnjeno: zagon z namizjem. Ponovni zagon: sudo reboot"; exit 0
fi

[ -f "$CILJ/stevec_app.py" ] || { echo "Ni $CILJ/stevec_app.py – najprej namesti aplikacijo."; exit 1; }
python3 -c "import pygame, PIL" || { echo "Manjka python3-pygame ali python3-pil."; exit 1; }
touch "$CILJ/nacin_app"

echo "== 1/5 Zagonska skripta z varovalko =="
cat > "$CILJ/zagon_hitro.sh" <<EOF
#!/bin/bash
# Teče kot sistemska storitev (hymer-stevec). Aplikacijo riše naravnost na zaslon (KMS), brez namizja.
echo "[zagon] skripta teče \$(cut -d' ' -f1 /proc/uptime) s po zagonu jedra" >> $CILJ/stevec_app.log
# na zaslon počaka aplikacija sama in medtem že pripravlja podobo
# besedilna konzola ne sme risati po zaslonu števca: prvi navidezni zaslon v grafični način (kot to naredi namizje)
( /usr/bin/python3 -c "import fcntl,os;fcntl.ioctl(os.open('/dev/tty0',os.O_RDWR),0x4B3A,1)" 2>/dev/null & )
n=0
while [ -f $CILJ/nacin_app ] && [ \$n -lt 3 ]; do
  /usr/bin/plymouth quit 2>/dev/null &
  echo "[zagon] \$(cut -d' ' -f1 /proc/uptime) s po zagonu jedra" >> $CILJ/stevec_app.log
  zac=\$SECONDS      # varovalka šteje samo zapored neuspele zagone, ne ustavitev po dolgi vožnji
  if runuser -u $UPORABNIK -- env HOME=$HOME SDL_VIDEODRIVER=kmsdrm HYMER_ZASLON=fb /usr/bin/python3 $CILJ/stevec_app.py >> $CILJ/stevec_app.log 2>&1; then n=0; elif [ \$((SECONDS-zac)) -gt 60 ]; then n=1; else n=\$((n+1)); fi
  sleep 1
done
rm -f /dev/shm/hymer-slika      # od tu naprej riše brskalnik: stražar slike miruje
echo "[zagon] namizje (števec v brskalniku ali varovalka po \$n neuspelih zagonih)" >> $CILJ/stevec_app.log
/usr/bin/python3 -c "import fcntl,os;fcntl.ioctl(os.open('/dev/tty0',os.O_RDWR),0x4B3A,0)" 2>/dev/null
systemctl start lightdm
exec sleep infinity
EOF
chmod +x "$CILJ/zagon_hitro.sh"
sudo chown "$UPORABNIK" "$CILJ/stevec_app.log" 2>/dev/null || true

echo "== 2/5 Storitev, ki se zažene zgodaj =="
sudo tee "$ENOTA" >/dev/null <<EOF
[Unit]
Description=Hymer števec – aplikacija naravnost na zaslon
# brez privzetih odvisnosti: ne čaka na preostali zagon sistema, samo na zapisljiv korenski disk
DefaultDependencies=no
After=systemd-remount-fs.service
Conflicts=getty@tty1.service shutdown.target
Before=shutdown.target

[Service]
ExecStart=$CILJ/zagon_hitro.sh
Restart=on-failure
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
# most do ESP32 ne rabi omrežja – naj ne čaka nanj
sudo sed -i 's/^After=network.target$/After=local-fs.target/' "$MOST"
sudo systemctl daemon-reload
sudo systemctl enable hymer-stevec.service
# prijavna vrstica na prvem navideznem zaslonu bi brisala sliko števca
sudo systemctl mask getty@tty1.service >/dev/null 2>&1 || true

echo "== 3/5 Zagon brez namizja (namizje ostane nameščeno) =="
sudo systemctl set-default multi-user.target
sudo loginctl enable-linger "$UPORABNIK"      # uporabniške storitve (oddaljeni dostop Raspberry Pi Connect) tečejo tudi brez prijave v namizje

echo "== 4/5 Storitve, ki jih števec ne rabi =="
sudo touch /etc/cloud/cloud-init.disabled
for s in $ODVEC; do sudo systemctl disable "$s" 2>/dev/null || true; done

# brez uvodne slike sistema (plymouth): napis HYMERMOBIL pokaže aplikacija sama, uvodna slika jo samo zadržuje
CMD=/boot/firmware/cmdline.txt
[ -f "$CMD.hymer-hitro" ] || sudo cp "$CMD" "$CMD.hymer-hitro"
sudo sed -i 's/ splash\b//; s/ plymouth.ignore-serial-consoles\b//' "$CMD"
# sporočila sistema ne smejo na zaslon števca: brez konzole na zaslonu (ostane serijska), brez izpisa stanja storitev,
# brez sistemske uvodne slike (ta preklaplja navidezne zaslone)
sudo sed -i 's/ console=tty[0-9]\b//' "$CMD"
grep -q 'plymouth.enable=' "$CMD" || sudo sed -i '1 s/$/ plymouth.enable=0/' "$CMD"
grep -q 'systemd.show_status=' "$CMD" || sudo sed -i '1 s/$/ systemd.show_status=false rd.systemd.show_status=false/' "$CMD"
# zaslon je vedno priklopljen: Linux naj ne preverja priklopa HDMI in slike ne nastavlja znova (zaslon bi vsakič za hip izgubil signal)
# ločljivost: 12,3" zaslon 1920x720 (njegova ploščica te ločljivosti sama ne javi, zato je vsiljena); stari Tovis ostane na 1080
SLIKA=1920x720MR@60D
grep -q '"tovis": *true' "$HOME/cockpit/nastavitve.json" 2>/dev/null && SLIKA=1920x1080@60D
grep -q 'video=HDMI-A-1:' "$CMD" || sudo sed -i "1 s/$/ video=HDMI-A-1:$SLIKA/" "$CMD"
grep -q 'drm_kms_helper.poll=' "$CMD" || sudo sed -i '1 s/$/ drm_kms_helper.poll=0/' "$CMD"

echo "== 5/5 Zagonski program: brez čakanja na omrežno namestitev =="
eeprom NET_INSTALL_AT_POWER_ON=0 NET_INSTALL_ENABLED=0 BOOT_UART=0
# brez iskanja kamere in zaslona na ploščatih kablih (CSI/DSI) – uporabljata se HDMI in USB
CFG=/boot/firmware/config.txt
[ -f "$CFG.hymer-hitro" ] || sudo cp "$CFG" "$CFG.hymer-hitro"
sudo sed -i 's/^camera_auto_detect=1/camera_auto_detect=0/; s/^display_auto_detect=1/display_auto_detect=0/' "$CFG"

echo
echo "Končano. Ponovni zagon:  sudo reboot"
echo "Nazaj na zagon z namizjem:  bash $CILJ/hiter_zagon.sh --nazaj && sudo reboot"
