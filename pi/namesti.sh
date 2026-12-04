#!/bin/bash
# Hymer Smart Cockpit – namestitev na Raspberry Pi 5 (en ukaz).
#   cd ~/hymer-pi && bash namesti.sh
# Skripto lahko poženeš večkrat – vsakič samo osveži namestitev.
set -e
cd "$(dirname "$0")"
UPORABNIK="$(id -un)"
DOM="$HOME"
CILJ="$DOM/cockpit"

if [ "$UPORABNIK" = "root" ]; then echo "Poženi brez sudo:  bash namesti.sh"; exit 1; fi
for f in index.html pi_bridge.py pi_loader.py; do
  [ -f "$f" ] || { echo "Manjka datoteka $f (vse datoteke morajo biti v isti mapi kot namesti.sh)"; exit 1; }
done

echo "== 1/6 Paketi (Python, serijska povezava, GPIO, Chromium) =="
sudo apt-get update -qq
sudo apt-get install -y python3-serial python3-websockets python3-gpiozero python3-dbus python3-gi bluez
sudo apt-get install -y python3-lgpio || true
sudo apt-get install -y chromium || sudo apt-get install -y chromium-browser

echo "== 2/6 Datoteke v $CILJ =="
mkdir -p "$CILJ"
cp index.html pi_bridge.py pi_loader.py "$CILJ/"
# daljinec za telefon (stran, ki jo Pi ponudi v lokalnem omrežju)
[ -f daljinec.html ] && cp daljinec.html "$CILJ/"
[ -f pi_ble.py ] && cp pi_ble.py "$CILJ/"
# način za mizo: kontakt (GPIO 17) še ni ožičen, zato se Pi NE ugasne sam
[ -f "$CILJ/nastavitve.json" ] || echo '{"kontakt": false, "smer": ""}' > "$CILJ/nastavitve.json"

echo "== 3/6 Dostop do ESP32 (USB) =="
sudo usermod -aG dialout,gpio,bluetooth "$UPORABNIK"

echo "== 4/6 Most ESP32 → števec (samodejni zagon, ponovni zagon ob sesutju) =="
sudo tee /etc/systemd/system/hymer-bridge.service >/dev/null <<EOF
[Unit]
Description=Hymer Cockpit – most ESP32 -> WebSocket
After=network.target

[Service]
User=$UPORABNIK
ExecStart=/usr/bin/python3 $CILJ/pi_bridge.py
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable hymer-bridge
sudo systemctl restart hymer-bridge

echo "== Bluetooth za Hymer Remote (telefon brez skupnega Wi-Fi) =="
sudo rfkill unblock bluetooth || true
sudo tee /etc/systemd/system/hymer-ble.service >/dev/null <<EOF
[Unit]
Description=Hymer Remote prek Bluetootha
After=bluetooth.target hymer-bridge.service
Wants=bluetooth.target

[Service]
User=$UPORABNIK
SupplementaryGroups=bluetooth
ExecStart=/usr/bin/python3 $CILJ/pi_ble.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable hymer-ble
sudo systemctl restart hymer-ble

echo "== 5/6 Števec na zaslonu ob prijavi =="
cat > "$CILJ/zagon_stevca.sh" <<EOF
#!/bin/bash
# Zažene nalagalnik (ta skrbi za Chromium in posodobitve). Zaklep prepreči dvojni zagon.
exec 9>/tmp/hymer-stevec.lock
flock -n 9 || exit 0
while true; do /usr/bin/python3 $CILJ/pi_loader.py; sleep 3; done
EOF
chmod +x "$CILJ/zagon_stevca.sh"
mkdir -p "$DOM/.config/autostart"
cat > "$DOM/.config/autostart/hymer-stevec.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Hymer števec
Exec=$CILJ/zagon_stevca.sh
X-GNOME-Autostart-enabled=true
EOF
# stara različica je uporabljala uporabniško storitev – izklopi, da se ne zažene dvakrat
systemctl --user disable --now hymer-cockpit 2>/dev/null || true

echo "== 6/6 Samodejna prijava, zaslon brez ugašanja, strojni nadzornik =="
sudo raspi-config nonint do_boot_behaviour B4 || true   # namizje s samodejno prijavo
sudo raspi-config nonint do_blanking 1 || true          # zaslon se ne ugasne
sudo mkdir -p /etc/systemd/system.conf.d
echo -e "[Manager]\nRuntimeWatchdogSec=15" | sudo tee /etc/systemd/system.conf.d/hymer-watchdog.conf >/dev/null

echo "== Napajanje: pretvornik 5 V / 10 A prek navadnega USB-C (brez USB-PD) =="
# Brez tega Pi 5 omeji USB vrata na 600 mA (ESP32, GPS) in javlja nizko napajanje.
CFG=/boot/firmware/config.txt
grep -q '^usb_max_current_enable=1' "$CFG" || echo 'usb_max_current_enable=1' | sudo tee -a "$CFG" >/dev/null
TMP=$(mktemp)
sudo rpi-eeprom-config > "$TMP"
if ! grep -q '^PSU_MAX_CURRENT=5000' "$TMP"; then
  sed -i '/^PSU_MAX_CURRENT=/d' "$TMP"
  echo 'PSU_MAX_CURRENT=5000' >> "$TMP"
  sudo rpi-eeprom-config --apply "$TMP" || echo "  ! EEPROM ni bil posodobljen – zaženi ročno: sudo rpi-eeprom-config --edit"
fi
rm -f "$TMP"

echo
echo "Končano. Ponovni zagon:  sudo reboot"
echo "Po zagonu se števec odpre sam. Stanje mostu:  journalctl -u hymer-bridge -f"
echo
echo "Daljinec za telefon (telefon mora biti v istem Wi-Fi omrežju kot Pi):"
echo "  http://$(hostname -I | awk '{print $1}'):8080   ali   http://$(hostname).local:8080"
echo "  Bluetooth (brez Wi-Fi): https://onemillionlaunch.github.io/hymer-b544-digital-cluster/pi/daljinec.html"
echo "    Android: Chrome, iPhone: brezplačna aplikacija Bluefy; v seznamu izberi Hymer."
echo "  PIN se prikaže na vrhu števca 3 minute po zagonu (shranjen je v $CILJ/nastavitve.json)."
