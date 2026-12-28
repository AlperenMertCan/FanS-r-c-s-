#!/usr/bin/env bash
# Root ile çalışır: 4 geçici modülü yükler, üç firmware modunu sırayla dener, sonra HER DURUMDA kaldırır.
# Kurulum yapmaz, yalnızca W_UW_PERF_PROF kullanır.
set -euo pipefail
export PATH=/usr/bin
A="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"; M="$(dirname "$A")/gecici-moduller"
MODS=(tuxedo_compatibility_check tuxedo_keyboard uniwill_wmi tuxedo_io)
[ "$(id -u)" = 0 ] || { echo "root değil"; exit 1; }
[ "$(uname -r)" = 7.4.0-3-cachyos ] || { echo "çekirdek farklı, DUR"; exit 1; }
for m in "${MODS[@]}" uniwill_laptop; do
  if [ -d "/sys/module/$m" ]; then echo "$m zaten yüklü, DUR"; exit 1; fi; done
cd "$M"; sha256sum -c --quiet SHA256SUMS
kaldir(){ local i; for ((i=${#MODS[@]}-1;i>=0;i--)); do
  if [ -d "/sys/module/${MODS[i]}" ]; then rmmod "${MODS[i]}" && echo "kaldırıldı: ${MODS[i]}" || echo "KALDIRILAMADI: ${MODS[i]}"; fi; done; }
trap kaldir EXIT; trap 'exit 130' INT TERM HUP
modprobe -a sparse-keymap led-class-multicolor
for m in "${MODS[@]}"; do insmod "./$m.ko"; echo "yüklendi: $m"; done
ls -l /dev/tuxedo_io
timeout -k 10 100 python3 -I -B "$A/mod-dene.py"
