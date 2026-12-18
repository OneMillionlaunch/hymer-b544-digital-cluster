#!/bin/bash
# Hymer števec – izbira, kaj se pokaže na zaslonu:
#   bash izberi_stevec.sh app         samostojna aplikacija (hiter zagon, ena podoba, navigacija brez zemljevida)
#   bash izberi_stevec.sh brskalnik   števec v brskalniku (vse teme, zemljevid, desni pas)
#   bash izberi_stevec.sh             pove, kaj je izbrano
# Preklop velja takoj (v nekaj sekundah) in ostane tudi po ponovnem zagonu.
cd "$(dirname "$0")"
case "$1" in
  app)
    python3 -c "import pygame, PIL" 2>/dev/null || { echo "Manjka python3-pygame ali python3-pil:  sudo apt-get install -y python3-pygame python3-pil"; exit 1; }
    touch nacin_app; echo "Izbrano: samostojna aplikacija" ;;
  brskalnik)
    rm -f nacin_app; echo "Izbrano: števec v brskalniku" ;;
  "")
    [ -f nacin_app ] && echo "Zdaj: samostojna aplikacija" || echo "Zdaj: števec v brskalniku"; exit 0 ;;
  *) echo "Uporaba: bash izberi_stevec.sh app | brskalnik"; exit 1 ;;
esac
# ustavi, kar teče; zanka zagon_stevca.sh čez 3 s zažene izbrano
pkill -f stevec_app.py 2>/dev/null
pkill -f force-media-title=hymer-radio 2>/dev/null
pkill -f pi_loader.py 2>/dev/null
pkill -f chromium 2>/dev/null
exit 0
